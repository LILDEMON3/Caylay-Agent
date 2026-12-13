"""Tier: DAL · Serve immutable skill bytes with no host filesystem or execution capability."""

from deepagents.backends import BackendProtocol, CompositeBackend, StateBackend  # type: ignore[import-untyped]
from deepagents.backends.protocol import (  # type: ignore[import-untyped]
    BackendFactory,
    EditResult,
    FileDownloadResponse,
    FileInfo,
    FileUploadResponse,
    GrepMatch,
    WriteResult,
)
from langchain.tools import ToolRuntime


class ImmutableFiles(BackendProtocol):
    def __init__(self, skills: dict[str, str]) -> None:
        self.files = {f"/{name}/SKILL.md": text for name, text in skills.items()}

    def ls_info(self, path: str) -> list[FileInfo]:
        root = path.rstrip("/") + "/"
        items: dict[str, bool] = {}
        for file in self.files:
            if file.startswith(root):
                name, separator, _ = file[len(root) :].partition("/")
                items[root + name + separator] = bool(separator)
        return [FileInfo(path=k, is_dir=v) for k, v in sorted(items.items())]

    def read(self, file_path: str, offset: int = 0, limit: int = 2000) -> str:
        content = self.files.get(file_path)
        if content is None:
            return "File unavailable"
        return "\n".join(content.splitlines()[offset : offset + limit])

    def download_files(self, paths: list[str]) -> list[FileDownloadResponse]:
        return [
            FileDownloadResponse(path=p, content=self.files[p].encode())
            if p in self.files
            else FileDownloadResponse(path=p, error="file_not_found")
            for p in paths
        ]

    def write(self, file_path: str, content: str) -> WriteResult:
        return WriteResult(error="Read only")

    def edit(
        self, file_path: str, old_string: str, new_string: str, replace_all: bool = False
    ) -> EditResult:
        return EditResult(error="Read only")

    def upload_files(self, files: list[tuple[str, bytes]]) -> list[FileUploadResponse]:
        return [FileUploadResponse(path=p, error="permission_denied") for p, _ in files]

    def grep_raw(
        self, pattern: str, path: str = "/", glob: str | None = None
    ) -> list[GrepMatch] | str:
        return "Use read_file for specific skills"

    def glob_info(self, pattern: str, path: str = "/") -> list[FileInfo]:
        return []


def backend(skills: dict[str, str]) -> BackendFactory:
    mounted = ImmutableFiles(skills)

    def factory(runtime: ToolRuntime) -> CompositeBackend:
        return CompositeBackend(
            default=ImmutableFiles({}),
            routes={
                "/skills/": mounted,
                "/scratch/": StateBackend(runtime),
            },
        )

    return factory
