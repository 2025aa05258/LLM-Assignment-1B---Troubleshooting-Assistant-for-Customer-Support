"""Build a provenance manifest for the acquired V2 source PDFs."""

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
    rights_note: str


SOURCES: tuple[Source, ...] = (
    Source(
        filename="asa-920-vpn-config.pdf",
        title="CLI Book 3: Cisco Secure Firewall ASA VPN CLI Configuration Guide, 9.20",
        url="https://www.cisco.com/c/en/us/td/docs/security/asa/asa920/configuration/vpn/asa-920-vpn-config.pdf",
        relevance="Cisco ASA remote-access and site-to-site VPN configuration and troubleshooting.",
        publisher="Cisco",
        rights_note="Cisco documentation; consult Cisco's terms before redistribution.",
    ),
    Source(
        filename="b-cisco-secure-client-admin-guide-5-1.pdf",
        title="Cisco Secure Client (including AnyConnect) Administrator Guide, Release 5.1",
        url="https://www.cisco.com/c/en/us/td/docs/security/vpn_client/anyconnect/Cisco-Secure-Client-5/admin/guide/b-cisco-secure-client-admin-guide-5-1.pdf",
        relevance="Enterprise remote-access client administration, deployment, and troubleshooting.",
        publisher="Cisco",
        rights_note="Cisco documentation; consult Cisco's terms before redistribution.",
    ),
    Source(
        filename="elb-ag.pdf",
        title="Elastic Load Balancing - Application Load Balancers",
        url="https://docs.aws.amazon.com/pdfs/elasticloadbalancing/latest/application/elb-ag.pdf",
        relevance="Application load balancer setup, listeners, target groups, health checks, and diagnostics.",
        publisher="Amazon Web Services",
        rights_note="AWS documentation; consult AWS's documentation terms before redistribution.",
    ),
    Source(
        filename="network-firewall-developer-guide.pdf",
        title="AWS Network Firewall - Developer Guide",
        url="https://docs.aws.amazon.com/pdfs/network-firewall/latest/developerguide/network-firewall-developer-guide.pdf",
        relevance="AWS network firewall policies, rules, logging, monitoring, and troubleshooting.",
        publisher="Amazon Web Services",
        rights_note="AWS documentation; consult AWS's documentation terms before redistribution.",
    ),
    Source(
        filename="vpc-ug.pdf",
        title="Amazon Virtual Private Cloud - User Guide",
        url="https://docs.aws.amazon.com/pdfs/vpc/latest/userguide/vpc-ug.pdf",
        relevance="VPC networking, routes, security groups, flow logs, and connection troubleshooting.",
        publisher="Amazon Web Services",
        rights_note="AWS documentation; consult AWS's documentation terms before redistribution.",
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
            "The local PDF set does not match the V2 source catalog. "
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
