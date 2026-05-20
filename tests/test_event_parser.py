from __future__ import annotations

from event_parser import parse_invocations


def test_oci_object_event_derives_document_ids() -> None:
    event = {
        "eventType": "com.oraclecloud.objectstorage.createobject",
        "data": {
            "resourceName": "projects/project-1/documents/document-1/source.md",
            "additionalDetails": {
                "bucketName": "docs",
                "namespace": "tenantns",
            },
        },
    }

    [payload] = parse_invocations(event)

    assert payload["projectId"] == "project-1"
    assert payload["documentId"] == "document-1"
    assert payload["targetId"] == "document-1"
    assert payload["jobType"] == "document"
    assert payload["objectName"] == "projects/project-1/documents/document-1/source.md"
    assert payload["bucketName"] == "docs"
    assert payload["namespace"] == "tenantns"


def test_direct_job_payload_is_normalized() -> None:
    [payload] = parse_invocations(
        {
            "embedding_job_id": "job-1",
            "project_id": "project-1",
            "job_type": "work_item",
            "target_id": "item-1",
        }
    )

    assert payload["embeddingJobId"] == "job-1"
    assert payload["projectId"] == "project-1"
    assert payload["jobType"] == "work_item"
    assert payload["targetId"] == "item-1"
