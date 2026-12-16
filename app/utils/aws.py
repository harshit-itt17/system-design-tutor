"""One place that turns settings into a boto3 Bedrock client (used by the LLM and embeddings)."""

from typing import Any

from app.config.settings import Settings


def bedrock_runtime_client(settings: Settings) -> Any:
    import boto3  # optional dependency: installed with the "bedrock" extra

    # Without explicit keys boto3 uses its standard chain (env, profile, SSO, IAM role).
    return boto3.client(
        "bedrock-runtime",
        region_name=settings.aws_region,
        aws_access_key_id=settings.aws_access_key_id.get_secret_value() if settings.aws_access_key_id else None,
        aws_secret_access_key=(
            settings.aws_secret_access_key.get_secret_value() if settings.aws_secret_access_key else None
        ),
    )
