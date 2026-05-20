from __future__ import annotations

from config import settings


class ObjectStorageClient:
    def download_text(
        self,
        object_name: str,
        *,
        bucket_name: str | None = None,
        namespace: str | None = None,
    ) -> str:
        bucket = bucket_name or settings.oci_object_storage_bucket
        resolved_namespace = namespace or settings.oci_object_storage_namespace
        if not bucket:
            raise RuntimeError("Set OCI_OBJECT_STORAGE_BUCKET or provide bucketName")
        if not resolved_namespace:
            raise RuntimeError("Set OCI_OBJECT_STORAGE_NAMESPACE or provide namespace")

        client = self._client()
        response = client.get_object(resolved_namespace, bucket, object_name)
        body = response.data.content
        if isinstance(body, bytes):
            return body.decode("utf-8")
        return body.read().decode("utf-8")

    def _client(self):
        try:
            import oci
        except ImportError as exc:  # pragma: no cover - optional deployment dependency
            raise RuntimeError("Install the oci extra to read OCI Object Storage") from exc

        if settings.oci_use_resource_principal:
            signer = oci.auth.signers.get_resource_principals_signer()
            return oci.object_storage.ObjectStorageClient(config={}, signer=signer)

        config_file = settings.oci_config_file or oci.config.DEFAULT_LOCATION
        config = oci.config.from_file(config_file, settings.oci_config_profile)
        return oci.object_storage.ObjectStorageClient(config)
