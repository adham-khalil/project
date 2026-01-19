"""Git branch management for agents."""

from pathlib import Path
from typing import List, Optional
import git
from git.exc import GitCommandError
import structlog

from orchestrator.config import config

logger = structlog.get_logger()


class BranchManager:
    """Manage git branches for agent workflows."""

    def __init__(self, repo_path: Optional[Path] = None):
        """Initialize branch manager.

        Args:
            repo_path: Path to git repository
        """
        self.repo_path = repo_path or config.orchestrator.project_path
        try:
            self.repo = git.Repo(self.repo_path)
            logger.info("branch_manager_initialized", repo_path=str(self.repo_path))
        except git.exc.InvalidGitRepositoryError:
            logger.warning("not_a_git_repo", path=str(self.repo_path))
            self.repo = None

    def create_branch(self, branch_name: str, from_branch: Optional[str] = None) -> bool:
        """Create a new branch.

        Args:
            branch_name: Name of the new branch
            from_branch: Branch to create from (defaults to develop)

        Returns:
            True if successful
        """
        if not self.repo:
            logger.error("no_git_repo")
            return False

        try:
            from_branch = from_branch or config.git.develop_branch

            # Ensure we're starting from the latest from_branch
            self.repo.git.fetch()
            self.repo.git.checkout(from_branch)
            self.repo.git.pull()

            # Create and checkout new branch
            self.repo.git.checkout("-b", branch_name)

            logger.info(
                "branch_created",
                branch_name=branch_name,
                from_branch=from_branch,
            )
            return True

        except GitCommandError as e:
            logger.error("branch_creation_failed", branch_name=branch_name, error=str(e))
            return False

    def checkout(self, branch_name: str) -> bool:
        """Checkout a branch.

        Args:
            branch_name: Branch to checkout

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            self.repo.git.checkout(branch_name)
            logger.info("branch_checked_out", branch_name=branch_name)
            return True
        except GitCommandError as e:
            logger.error("checkout_failed", branch_name=branch_name, error=str(e))
            return False

    def get_current_branch(self) -> Optional[str]:
        """Get the current branch name.

        Returns:
            Current branch name or None
        """
        if not self.repo:
            return None

        try:
            return self.repo.active_branch.name
        except Exception as e:
            logger.error("get_current_branch_failed", error=str(e))
            return None

    def list_branches(self, remote: bool = False) -> List[str]:
        """List all branches.

        Args:
            remote: If True, list remote branches

        Returns:
            List of branch names
        """
        if not self.repo:
            return []

        try:
            if remote:
                branches = [ref.name for ref in self.repo.remotes.origin.refs]
            else:
                branches = [head.name for head in self.repo.heads]
            return branches
        except Exception as e:
            logger.error("list_branches_failed", remote=remote, error=str(e))
            return []

    def delete_branch(self, branch_name: str, force: bool = False) -> bool:
        """Delete a branch.

        Args:
            branch_name: Branch to delete
            force: Force delete even if not merged

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            flag = "-D" if force else "-d"
            self.repo.git.branch(flag, branch_name)
            logger.info("branch_deleted", branch_name=branch_name, force=force)
            return True
        except GitCommandError as e:
            logger.error("branch_deletion_failed", branch_name=branch_name, error=str(e))
            return False

    def merge(self, branch_name: str, squash: bool = False) -> bool:
        """Merge a branch into the current branch.

        Args:
            branch_name: Branch to merge
            squash: If True, use squash merge

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            if squash:
                self.repo.git.merge("--squash", branch_name)
            else:
                self.repo.git.merge(branch_name)

            logger.info("branch_merged", branch_name=branch_name, squash=squash)
            return True
        except GitCommandError as e:
            logger.error("merge_failed", branch_name=branch_name, error=str(e))
            return False

    def has_conflicts(self) -> bool:
        """Check if there are merge conflicts.

        Returns:
            True if conflicts exist
        """
        if not self.repo:
            return False

        try:
            # Check for unmerged paths
            unmerged = self.repo.index.unmerged_blobs()
            return len(unmerged) > 0
        except Exception as e:
            logger.error("conflict_check_failed", error=str(e))
            return False

    def get_conflicted_files(self) -> List[str]:
        """Get list of files with conflicts.

        Returns:
            List of file paths with conflicts
        """
        if not self.repo:
            return []

        try:
            unmerged = self.repo.index.unmerged_blobs()
            return list(unmerged.keys())
        except Exception as e:
            logger.error("get_conflicted_files_failed", error=str(e))
            return []

    def pull(self, branch_name: Optional[str] = None) -> bool:
        """Pull latest changes from remote.

        Args:
            branch_name: Branch to pull (defaults to current)

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            if branch_name:
                self.checkout(branch_name)
            self.repo.git.pull()
            logger.info("pulled_changes", branch=branch_name or self.get_current_branch())
            return True
        except GitCommandError as e:
            logger.error("pull_failed", branch=branch_name, error=str(e))
            return False

    def push(self, branch_name: Optional[str] = None, set_upstream: bool = False) -> bool:
        """Push changes to remote.

        Args:
            branch_name: Branch to push (defaults to current)
            set_upstream: If True, set upstream tracking

        Returns:
            True if successful
        """
        if not self.repo:
            return False

        try:
            branch = branch_name or self.get_current_branch()
            if set_upstream:
                self.repo.git.push("--set-upstream", "origin", branch)
            else:
                self.repo.git.push("origin", branch)

            logger.info("pushed_changes", branch=branch, set_upstream=set_upstream)
            return True
        except GitCommandError as e:
            logger.error("push_failed", branch=branch_name, error=str(e))
            return False


# Global branch manager instance
branch_manager = BranchManager()
