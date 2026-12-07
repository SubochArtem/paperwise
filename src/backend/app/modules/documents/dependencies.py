from typing import Annotated, cast

from fastapi import Depends, Request

from app.modules.documents.ports import FileStorage


def get_file_storage(request: Request) -> FileStorage:
    return cast(FileStorage, request.app.state.file_storage)


FileStorageDep = Annotated[FileStorage, Depends(get_file_storage)]
