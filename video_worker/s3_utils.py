"""
boto3 helpers for the encode worker's S3 access.
"""
from boto3.s3.transfer import TransferConfig
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
import boto3

S3Error = (ClientError, BotoCoreError, NoCredentialsError)


def s3_client(aws_access_key_id=None, aws_secret_access_key=None):
    kwargs = {}
    if aws_access_key_id and aws_secret_access_key:
        kwargs['aws_access_key_id'] = aws_access_key_id
        kwargs['aws_secret_access_key'] = aws_secret_access_key
    return boto3.client('s3', **kwargs)


def download_file(client, bucket, key, filename):
    client.download_file(Bucket=bucket, Key=key, Filename=filename)


def upload_file(
    client,
    filename,
    bucket,
    key,
    acl=None,
    multipart_threshold=None,
    multipart_chunksize=10 * 1024 * 1024,
):
    extra_args = {}
    if acl:
        extra_args['ACL'] = acl
    config = None
    if multipart_threshold is not None:
        # boto3 rejects threshold <= 0; treat 0 as "always multipart" (threshold=1).
        threshold = max(int(multipart_threshold), 1)
        config = TransferConfig(
            multipart_threshold=threshold,
            multipart_chunksize=int(multipart_chunksize),
        )
    client.upload_file(
        Filename=filename,
        Bucket=bucket,
        Key=key,
        ExtraArgs=extra_args or None,
        Config=config,
    )
