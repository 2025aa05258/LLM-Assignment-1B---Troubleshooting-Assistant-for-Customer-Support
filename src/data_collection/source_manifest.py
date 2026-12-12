"""Build a provenance manifest for acquired Red Hat documentation PDFs."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class Source:
    """Verified source details for one acquired vendor PDF."""

    filename: str
    title: str
    url: str
    relevance: str
    publisher: str
    license_name: str
    license_url: str
    rights_note: str


RED_HAT_LICENSE = "Creative Commons Attribution-ShareAlike 3.0 Unported"
RED_HAT_LICENSE_URL = "https://creativecommons.org/licenses/by-sa/3.0/"


SOURCES: tuple[Source, ...] = (
    Source(
        filename=(
            "red_hat_enterprise_linux-9-monitoring_and_managing_system_status_"
            "and_performance-en-us.pdf"
        ),
        title="Red Hat Enterprise Linux 9.0 Monitoring and managing system status and performance",
        url=(
            "https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/"
            "9/html/monitoring_and_managing_system_status_and_performance/index"
        ),
        relevance="Diagnosing and optimizing RHEL system performance, status, and resource utilization.",
        publisher="Red Hat",
        license_name=RED_HAT_LICENSE,
        license_url=RED_HAT_LICENSE_URL,
        rights_note=(
            "The PDF legal notice licenses the documentation text and "
            "illustrations under CC BY-SA 3.0 Unported, except as otherwise "
            "noted. Red Hat trademarks remain subject to separate terms."
        ),
    ),
    Source(
        filename=(
            "Red_Hat_Enterprise_Linux-9-Automating_system_administration_by_"
            "using_RHEL_system_roles-en-US.pdf"
        ),
        title="Red Hat Enterprise Linux 9 Automating system administration by using RHEL system roles",
        url=(
            "https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/"
            "9/html/automating_system_administration_by_using_rhel_system_roles/index"
        ),
        relevance="Repeatable system administration and configuration automation with RHEL system roles.",
        publisher="Red Hat",
        license_name=RED_HAT_LICENSE,
        license_url=RED_HAT_LICENSE_URL,
        rights_note=(
            "The PDF legal notice licenses the documentation text and "
            "illustrations under CC BY-SA 3.0 Unported, except as otherwise "
            "noted. Red Hat trademarks remain subject to separate terms."
        ),
    ),
    Source(
        filename="red_hat_enterprise_linux-9-configuring_and_managing_networking-en-us.pdf",
        title="Red Hat Enterprise Linux 9 Configuring and managing networking",
        url=(
            "https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/"
            "9/html/configuring_and_managing_networking/index"
        ),
        relevance="Configuring network interfaces, connections, routing, and advanced networking on RHEL.",
        publisher="Red Hat",
        license_name=RED_HAT_LICENSE,
        license_url=RED_HAT_LICENSE_URL,
        rights_note=(
            "The PDF legal notice licenses the documentation text and "
            "illustrations under CC BY-SA 3.0 Unported, except as otherwise "
            "noted. Red Hat trademarks remain subject to separate terms."
        ),
    ),
    Source(
        filename="red_hat_enterprise_linux-9-configuring_and_managing_virtualization-en-us.pdf",
        title="Red Hat Enterprise Linux 9 Configuring and managing virtualization",
        url=(
            "https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/"
            "9/html/configuring_and_managing_virtualization/index"
        ),
        relevance="Operating and troubleshooting RHEL virtualization hosts and virtual machines.",
        publisher="Red Hat",
        license_name=RED_HAT_LICENSE,
        license_url=RED_HAT_LICENSE_URL,
        rights_note=(
            "The PDF legal notice licenses the documentation text and "
            "illustrations under CC BY-SA 3.0 Unported, except as otherwise "
            "noted. Red Hat trademarks remain subject to separate terms."
        ),
    ),
    Source(
        filename=(
            "red_hat_enterprise_linux-9-managing_idm_users_groups_hosts_and_"
            "access_control_rules-en-us.pdf"
        ),
        title="Red Hat Enterprise Linux 9 Managing IdM users, groups, hosts, and access control rules",
        url=(
            "https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/"
            "9/html/managing_idm_users_groups_hosts_and_access_control_rules/index"
        ),
        relevance="Troubleshooting Identity Management identities, groups, hosts, and access controls.",
        publisher="Red Hat",
        license_name=RED_HAT_LICENSE,
        license_url=RED_HAT_LICENSE_URL,
        rights_note=(
            "The PDF legal notice licenses the documentation text and "
            "illustrations under CC BY-SA 3.0 Unported, except as otherwise "
            "noted. Red Hat trademarks remain subject to separate terms."
        ),
    ),
)


def build_manifest(
    raw_directory: Path,
    manifest_path: Path,
) -> list[dict[str, object]]:
    """Record metadata and SHA-256 hashes for the locally acquired PDFs.

    This function never downloads, renames, modifies, or overwrites source PDFs.
    """
    sources_by_filename = {source.filename: source for source in SOURCES}
    pdf_paths = sorted(raw_directory.glob("*.pdf"))
    if not pdf_paths:
        raise FileNotFoundError(f"No PDF sources found in {raw_directory}")

    unknown = [path.name for path in pdf_paths if path.name not in sources_by_filename]
    missing = sorted(set(sources_by_filename) - {path.name for path in pdf_paths})
    if unknown or missing:
        raise ValueError(
            "The local PDF set does not match the Red Hat source catalog. "
            f"Unknown files: {unknown}; missing files: {missing}."
        )

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, object]] = []
    for pdf_path in pdf_paths:
        source = sources_by_filename[pdf_path.name]
        content = pdf_path.read_bytes()
        if not content.startswith(b"%PDF-"):
            raise ValueError(f"Source is not a valid PDF: {pdf_path}")

        with pymupdf.open(pdf_path) as document:
            page_count = document.page_count
            embedded_title = document.metadata.get("title", "")
        if page_count == 0:
            raise ValueError(f"PDF contains no pages: {pdf_path}")

        records.append(
            {
                **asdict(source),
                "local_path": str(pdf_path),
                "embedded_title": embedded_title,
                "page_count": page_count,
                "size_bytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
        )

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "variant": "V2",
        "use_case": "Troubleshooting Assistant for Customer Support",
        "domain": "Telecom / SaaS / Cloud Infrastructure",
        "objective": (
            "Support ticket deflection for documented routine Tier-1 issues"
        ),
        "source_count": len(records),
        "sources": records,
    }
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    LOGGER.info("Recorded %d source PDFs in %s", len(records), manifest_path)
    return records


def main() -> None:
    """Record the acquired PDF set without making network requests."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw_pdfs"))
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("reports/source_manifest.json"),
    )
    arguments = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    build_manifest(arguments.raw_dir, arguments.manifest)


if __name__ == "__main__":
    main()
