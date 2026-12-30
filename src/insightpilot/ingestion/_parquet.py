"""Read a single flat Parquet snapshot without dataset or filesystem discovery."""

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ._common import IngestionError, check_size, headers


def _inspect(reader: pq.ParquetFile) -> list[str]:
    meta = reader.metadata
    check_size(meta.num_rows, meta.num_columns)
    names = headers(reader.schema_arrow.names)
    if any(pa.types.is_nested(field.type) for field in reader.schema_arrow):
        raise IngestionError(
            "schema", "Export flat Parquet columns without nested values."
        )
    if meta.num_row_groups > 1024:
        raise IngestionError("limit", "Export fewer Parquet row groups.")
    expanded = 0
    for i in range(meta.num_row_groups):
        group = meta.row_group(i)
        for j in range(group.num_columns):
            chunk = group.column(j)
            if chunk.file_path or chunk.total_uncompressed_size < 0:
                raise IngestionError(
                    "malformed", "Export a self-contained Parquet file."
                )
            expanded += chunk.total_uncompressed_size
            check_size(0, 0, expanded)
    return names


def _batches(reader: pq.ParquetFile, schema: pa.Schema) -> pa.Table:
    batches = []
    rows = size = 0
    for batch in reader.iter_batches(batch_size=1024, use_threads=False):
        rows += batch.num_rows
        columns = []
        for field, column in zip(schema, batch.columns, strict=True):
            if pa.types.is_dictionary(column.type) and not pa.types.is_dictionary(
                field.type
            ):
                # Count the referenced bytes before expanding repeated values.
                lengths = pc.binary_length(column.dictionary)
                payload = pc.sum(pc.take(lengths, column.indices)).as_py() or 0
                check_size(rows, len(schema), size + payload)
                column = column.dictionary_decode()
            size += column.nbytes
            check_size(rows, len(schema), size)
            columns.append(column)
        batches.append(pa.RecordBatch.from_arrays(columns, schema=schema))
    if rows != reader.metadata.num_rows:
        raise IngestionError("malformed", "Re-export the incomplete Parquet file.")
    return pa.Table.from_batches(batches, schema=schema)


def read_parquet(data: bytes) -> pd.DataFrame:
    options = dict(
        pre_buffer=False,
        thrift_string_size_limit=2 * 1024**2,
        thrift_container_size_limit=100_000,
        schema_depth_limit=16,
        page_checksum_verification=True,
        arrow_extensions_enabled=False,
    )
    try:
        with pq.ParquetFile(pa.BufferReader(data), **options) as reader:
            names = _inspect(reader)
            schema = reader.schema_arrow
            meta = reader.metadata
        # Reuse the validated footer to select byte columns by their original names.
        byte_columns = [
            field.name
            for field in schema
            if field.type
            in (pa.string(), pa.binary(), pa.large_string(), pa.large_binary())
        ]
        with pq.ParquetFile(
            pa.BufferReader(data),
            metadata=meta,
            read_dictionary=byte_columns,
            **options,
        ) as reader:
            table = _batches(reader, schema)
        table.validate(full=True)
        return table.rename_columns(names).to_pandas(
            types_mapper=pd.ArrowDtype, ignore_metadata=True, use_threads=False
        )
    except IngestionError:
        raise
    except (
        pa.ArrowInvalid,
        pa.ArrowNotImplementedError,
        pa.ArrowTypeError,
        OSError,
        UnicodeError,
    ):
        raise IngestionError(
            "malformed", "Re-export a valid, supported Parquet file."
        ) from None
