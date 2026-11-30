"""Copy existing local PCBGuard objects into a MinIO bucket without deleting the source."""

from __future__ import annotations

import argparse
import mimetypes
from pathlib import Path

from minio import Minio
from minio.error import S3Error


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        default="storage",
        help="Local storage directory, relative to the backend directory by default",
    )
    parser.add_argument("--endpoint", default="localhost:9000")
    parser.add_argument("--access-key", default="pcbguard")
    parser.add_argument("--secret-key", required=True)
    parser.add_argument("--bucket", default="pcbguard-assets")
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite objects that already exist in the target bucket",
    )
    return parser.parse_args()


def resolve_source(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = Path(__file__).resolve().parents[1] / path
    return path.resolve()


def copy_storage(source: Path, client: Minio, bucket: str, overwrite: bool) -> int:
    if not source.is_dir():
        raise FileNotFoundError(f"本地存储目录不存在：{source}")

    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)

    copied = 0
    skipped = 0
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        key = path.relative_to(source).as_posix()
        if not overwrite:
            try:
                client.stat_object(bucket, key)
                skipped += 1
                continue
            except S3Error as error:
                if error.code not in {"NoSuchKey", "NoSuchObject", "NotFound"}:
                    raise
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        client.fput_object(bucket, key, str(path), content_type=content_type)
        copied += 1
        print(f"已复制：{key}")

    print(f"存储迁移完成：新增 {copied} 个对象，跳过 {skipped} 个对象；源文件未删除")
    return copied


if __name__ == "__main__":
    arguments = parse_args()
    minio = Minio(
        arguments.endpoint,
        access_key=arguments.access_key,
        secret_key=arguments.secret_key,
        secure=False,
    )
    copy_storage(resolve_source(arguments.source), minio, arguments.bucket, arguments.overwrite)
