#!/usr/bin/env python3
"""Inventory an available source tree without executing project code or printing source lines."""

import argparse
import json
import os
import re
import stat
from collections import Counter
from pathlib import Path

SKIP = {
    ".git", ".hg", ".svn", ".idea", ".vscode", ".gradle", ".next", ".nuxt", ".venv",
    ".terraform", "__pycache__", "node_modules", "bin", "obj", "dist", "target", "build",
    "coverage", "vendor", "venv", "secrets", ".secrets",
}
MANIFESTS = {
    "go.mod", "go.work", "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle",
    "settings.gradle.kts", "package.json", "pnpm-workspace.yaml", "pyproject.toml",
    "requirements.txt", "cargo.toml", "composer.json", "gemfile", "package.swift",
    "directory.build.props", "directory.packages.props", "global.json",
}
SOURCE = {
    ".cs", ".fs", ".vb", ".go", ".java", ".kt", ".kts", ".py", ".rs", ".rb", ".php",
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".vue", ".svelte", ".swift", ".dart", ".scala",
    ".sql", ".proto", ".graphql", ".prisma", ".csproj", ".fsproj", ".vbproj",
    ".slnx", ".kts", ".gradle",
}
MAX_BYTES = 1024 * 1024
# Hints for the reviewer. One matching location per file and signal is enough.
PATTERNS = {
    "module_links": r"ProjectReference|<module>|project\(['\"]|<Project Path=",
    "http_rpc": (
        r"Map(Get|Post|Put|Delete|Patch|Group)\(|@(?:RestController|RequestMapping|GetMapping)"
        r"|\[Http\w+\b|HandleFunc\(|\b(?-i:GET|POST|PUT|PATCH|DELETE)\(|\brpc\s+\w+"
        r"|(?:app|router|route)\.(?:get|post|put|patch|delete)\("
    ),
    "events": (
        r"\b(?:KafkaListener|RabbitListener|IConsumer|EventHandler|KafkaProducer|KafkaConsumer"
        r"|MessageHandler|PublishAsync|Subscribe|ReadMessage|outbox)\b"
    ),
    "handlers": r"\b(?:IRequestHandler|ICommandHandler|IQueryHandler|CommandHandler|QueryHandler|MediatR|AggregateRoot)\b",
    "data_access": r"\b(?:DbContext|DbSet|JpaRepository|EntityManager|pgxpool|MongoClient|RedisClient|PrismaClient|create_engine)\b",
    "model_migrations": r"\b(?:ModelSnapshot|MigrationBuilder|OnModelCreating|MigrationInterface|CreateModel|AlterField)\b",
    "metrics": (
        r"\b(?:CreateCounter|CreateHistogram|AddMeter|NewCounter(?:Vec)?|NewHistogram(?:Vec)?"
        r"|MeterRegistry|Histogram|Gauge|Int64Counter|AddOpenTelemetry|prometheus_client)\b"
    ),
}
SIGNALS = {key: re.compile(expr, re.I) for key, expr in PATTERNS.items()}


def inventory(root, limit=5):
    manifests, signals, skipped = [], {}, Counter()
    files_seen = scanned = 0

    def record(group, path, line=None):
        entry = signals.setdefault(group, {"files": 0, "samples": []})
        entry["files"] += 1
        if len(entry["samples"]) < limit:
            entry["samples"].append(f"{path}:{line}" if line else path)

    def inaccessible(_):
        skipped["unreadable_dirs"] += 1

    for parent, dirs, names in os.walk(root, onerror=inaccessible):
        base = Path(parent)
        keep = []
        for name in sorted(dirs):
            if name in SKIP or (base / name).is_symlink():
                skipped["excluded_dirs"] += 1
            else:
                keep.append(name)
        dirs[:] = keep
        for name in sorted(names):
            files_seen += 1
            file = base / name
            path = file.relative_to(root).as_posix()
            lower, ext = name.lower(), file.suffix.lower()
            try:
                info = file.lstat()
                if not stat.S_ISREG(info.st_mode) or lower.startswith(".env") or "secret" in lower:
                    skipped["excluded_files"] += 1
                    continue
                if lower in MANIFESTS or ext in {".sln", ".slnx", ".csproj", ".fsproj", ".vbproj"}:
                    manifests.append(path)
                parts = set(path.lower().split("/"))
                if ext in {".md", ".adoc", ".rst", ".dsl", ".puml"}:
                    record("docs", path)
                if ext in {".proto", ".graphql", ".avsc"} or lower.startswith(("openapi", "asyncapi", "swagger")):
                    record("contracts", path)
                if ext == ".sql" or parts & {"migrations", "migration", "changelog"}:
                    record("db_scripts", path)
                if (lower.startswith(("dockerfile", "docker-compose", "compose.", "jenkinsfile"))
                        or ext == ".tf" or parts & {"k8s", "helm", "deploy", "workflows"}):
                    record("delivery", path)
                if (parts & {"test", "tests", "__tests__"}
                        or re.search(r"(?:^test_|[_.]test\.|\.spec\.|tests?\.)", lower)):
                    record("tests", path)
                if ext not in SOURCE and lower != "pom.xml":
                    skipped["path_only"] += 1
                    continue
                if info.st_size > MAX_BYTES:
                    skipped["oversized"] += 1
                    continue
                with file.open("rb") as stream:
                    data = stream.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    skipped["oversized"] += 1
                    continue
                source = data.decode("utf-8")
            except (OSError, UnicodeDecodeError):
                skipped["unreadable_files"] += 1
                continue
            scanned += 1
            for group, pattern in SIGNALS.items():
                match = pattern.search(source)
                if match:
                    record(group, path, source.count("\n", 0, match.start()) + 1)

    return {"files_seen": files_seen, "content_scanned": scanned, "skipped": dict(skipped),
            "manifests": manifests, "signals": signals}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Корень целевого проекта")
    parser.add_argument("--limit", type=int, default=5, help="Число примеров на признак")
    args = parser.parse_args()
    if not args.root.is_dir() or args.limit < 1:
        parser.error("Укажите существующий каталог и положительный лимит")
    print(json.dumps(inventory(args.root.resolve(), args.limit), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
