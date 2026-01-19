"""Git operation tools for agents."""

from pathlib import Path
from typing import List, Optional
import git
from git.exc import GitCommandError
import structlog

from orchestrator.config import config
from orchestrator.git_ops.branch_manager import branch_manager

logger = structlog.get_logger()


class GitTools:
    """Tools for git operations that agents can use."""

    def __init__(self, repo_path: Optional[Path] = None):
        """Initialize git tools.

        Args:
            repo_path: Path to git repository
        """
        self.repo_path = repo_path or config.orchestrator.project_path
        try:
            self.repo = git.Repo(self.repo_path)
        except git.exc.InvalidGitRepositoryError:
            self.repo = None
            logger.warning("not_a_git_repo", path=str(self.repo_path))

    def add_files(self, file_paths: List[str]) -> bool:
        """Add files to git staging.

        Args:
            file_paths: List of file paths to add

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            self.repo.index.add(file_paths)
            logger.info("files_added_to_staging", count=len(file_paths))
            return True
        except Exception as e:
            logger.error("add_files_failed", error=str(e))
            return False

    def commit(self, message: str, author_name: Optional[str] = None, author_email: Optional[str] = None) -> bool:
        """Create a git commit.

        Args:
            message: Commit message
            author_name: Optional author name
            author_email: Optional author email

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            # Set author if provided
            if author_name and author_email:
                author = git.Actor(author_name, author_email)
                self.repo.index.commit(message, author=author)
            else:
                # Use config defaults
                author = git.Actor(
                    config.git.commit_author_name,
                    config.git.commit_author_email,
                )
                self.repo.index.commit(message, author=author)

            logger.info("commit_created", message=message[:50])
            return True
        except Exception as e:
            logger.error("commit_failed", error=str(e))
            return False

    def get_status(self) -> dict:
        """Get git status.

        Returns:
            Dictionary with status information
        """
        if not self.repo:
            return {}

        try:
            status = {
                "branch": branch_manager.get_current_branch(),
                "modified": [item.a_path for item in self.repo.index.diff(None)],
                "staged": [item.a_path for item in self.repo.index.diff("HEAD")],
                "untracked": self.repo.untracked_files,
                "is_dirty": self.repo.is_dirty(),
            }
            return status
        except Exception as e:
            logger.error("get_status_failed", error=str(e))
            return {}

    def get_diff(self, cached: bool = False) -> str:
        """Get git diff.

        Args:
            cached: If True, show staged changes

        Returns:
            Diff string
        """
        if not self.repo:
            return ""

        try:
            if cached:
                return self.repo.git.diff("--cached")
            return self.repo.git.diff()
        except Exception as e:
            logger.error("get_diff_failed", error=str(e))
            return ""

    def get_last_commit(self) -> Optional[dict]:
        """Get information about the last commit.

        Returns:
            Dictionary with commit info or None
        """
        if not self.repo:
            return None

        try:
            commit = self.repo.head.commit
            return {
                "sha": commit.hexsha,
                "short_sha": commit.hexsha[:7],
                "message": commit.message.strip(),
                "author": str(commit.author),
                "committed_date": commit.committed_datetime.isoformat(),
            }
        except Exception as e:
            logger.error("get_last_commit_failed", error=str(e))
            return None

    def get_commit_history(self, max_count: int = 10, branch: Optional[str] = None) -> List[dict]:
        """Get commit history.

        Args:
            max_count: Maximum number of commits
            branch: Branch to get history from

        Returns:
            List of commit dictionaries
        """
        if not self.repo:
            return []

        try:
            if branch:
                commits = list(self.repo.iter_commits(branch, max_count=max_count))
            else:
                commits = list(self.repo.iter_commits(max_count=max_count))

            return [
                {
                    "sha": c.hexsha[:7],
                    "message": c.message.strip(),
                    "author": str(c.author),
                    "date": c.committed_datetime.isoformat(),
                }
                for c in commits
            ]
        except Exception as e:
            logger.error("get_commit_history_failed", error=str(e))
            return []


# Global git tools instance
git_tools = GitTools()
