"""File operation tools for agents."""

from pathlib import Path
from typing import Optional
import structlog

logger = structlog.get_logger()


class FileTools:
    """Tools for file operations."""

    @staticmethod
    def read_file(file_path: Path) -> Optional[str]:
        """Read content from a file.

        Args:
            file_path: Path to file

        Returns:
            File content or None if failed
        """
        try:
            with open(file_path, "r") as f:
                content = f.read()
            logger.info("file_read", path=str(file_path), size=len(content))
            return content
        except Exception as e:
            logger.error("file_read_failed", path=str(file_path), error=str(e))
            return None

    @staticmethod
    def write_file(file_path: Path, content: str, create_dirs: bool = True) -> bool:
        """Write content to a file.

        Args:
            file_path: Path to file
            content: Content to write
            create_dirs: Create parent directories if they don't exist

        Returns:
            True if successful
        """
        try:
            if create_dirs:
                file_path.parent.mkdir(parents=True, exist_ok=True)

            with open(file_path, "w") as f:
                f.write(content)

            logger.info("file_written", path=str(file_path), size=len(content))
            return True
        except Exception as e:
            logger.error("file_write_failed", path=str(file_path), error=str(e))
            return False

    @staticmethod
    def append_file(file_path: Path, content: str) -> bool:
        """Append content to a file.

        Args:
            file_path: Path to file
            content: Content to append

        Returns:
            True if successful
        """
        try:
            with open(file_path, "a") as f:
                f.write(content)
            logger.info("file_appended", path=str(file_path), size=len(content))
            return True
        except Exception as e:
            logger.error("file_append_failed", path=str(file_path), error=str(e))
            return False

    @staticmethod
    def file_exists(file_path: Path) -> bool:
        """Check if file exists.

        Args:
            file_path: Path to file

        Returns:
            True if exists
        """
        return file_path.exists() and file_path.is_file()

    @staticmethod
    def delete_file(file_path: Path) -> bool:
        """Delete a file.

        Args:
            file_path: Path to file

        Returns:
            True if successful
        """
        try:
            if file_path.exists():
                file_path.unlink()
                logger.info("file_deleted", path=str(file_path))
                return True
            return False
        except Exception as e:
            logger.error("file_delete_failed", path=str(file_path), error=str(e))
            return False


# Global file tools instance
file_tools = FileTools()
