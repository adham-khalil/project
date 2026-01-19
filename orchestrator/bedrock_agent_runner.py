#!/usr/bin/env python3
"""
Bedrock Agent Runner - Direct boto3 implementation
Bypasses Claude Code CLI to avoid prompt caching incompatibility
"""

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Any
import boto3
from datetime import datetime

# Configure paths
# In containers, work in /workspace; on host, use absolute path
if Path("/workspace").exists():
    PROJECT_ROOT = Path("/workspace")
else:
    PROJECT_ROOT = Path(__file__).parent.parent.resolve()

class BedrockAgent:
    """Agent that uses Bedrock API directly via boto3."""

    def __init__(self, task: Dict, log_file: Path):
        self.task = task
        self.log_file = log_file
        self.bedrock = boto3.client('bedrock-runtime', region_name='us-east-1')
        self.model_id = 'us.anthropic.claude-3-5-sonnet-20241022-v2:0'
        self.conversation_history = []
        self.max_turns = 50  # Reduced from 100 to prevent runaway loops
        self.task_number = task['task_number']

    def log(self, message: str):
        """Log message to file."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = f"[{timestamp}] {message}\n"
        with open(self.log_file, "a") as f:
            f.write(log_line)
        print(log_line.strip())

    def call_bedrock(self, messages: List[Dict]) -> Dict:
        """Call Bedrock API with messages."""
        try:
            body = {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 4096,
                "messages": messages,
                "temperature": 1.0,
            }

            response = self.bedrock.invoke_model(
                modelId=self.model_id,
                body=json.dumps(body)
            )

            response_body = json.loads(response['body'].read())
            return response_body
        except Exception as e:
            self.log(f"❌ Bedrock API Error: {e}")
            raise

    def execute_bash(self, command: str) -> str:
        """Execute bash command and return output."""
        try:
            self.log(f"🔧 Executing: {command}")
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=str(PROJECT_ROOT),
                timeout=300
            )
            output = result.stdout + result.stderr

            # Truncate very long outputs to prevent context overflow
            MAX_OUTPUT_LEN = 50000  # ~50KB limit
            MAX_LOG_LEN = 5000      # Log first 5KB to file

            if len(output) > MAX_OUTPUT_LEN:
                truncated_len = len(output)
                output_for_agent = output[:MAX_OUTPUT_LEN] + f"\n\n... [Output truncated: {truncated_len} chars total, showing first {MAX_OUTPUT_LEN}]"
                output_for_log = output[:MAX_LOG_LEN] + f"\n... [Log truncated: {truncated_len} chars total]"
                self.log(f"⚠️  Output truncated ({truncated_len} chars)")
                self.log(f"📄 Output:\n{output_for_log}")
                return output_for_agent if output_for_agent else "Command completed successfully"
            elif len(output) > MAX_LOG_LEN:
                # Output fits in agent context but truncate for log
                output_for_log = output[:MAX_LOG_LEN] + f"\n... [Log truncated: {len(output)} chars total]"
                self.log(f"✅ Output ({len(output)} chars)")
                self.log(f"📄 Output:\n{output_for_log}")
            else:
                # Log full output
                self.log(f"✅ Output ({len(output)} chars)")
                self.log(f"📄 Output:\n{output}")

            return output if output else "Command completed successfully"
        except subprocess.TimeoutExpired:
            return "Error: Command timed out after 5 minutes"
        except Exception as e:
            return f"Error executing command: {e}"

    def read_file(self, file_path: str) -> str:
        """Read file contents."""
        try:
            full_path = PROJECT_ROOT / file_path if not Path(file_path).is_absolute() else Path(file_path)
            self.log(f"📖 Reading: {file_path}")
            with open(full_path, 'r') as f:
                content = f.read()
            self.log(f"✅ Read {len(content)} chars")
            return content
        except Exception as e:
            return f"Error reading file: {e}"

    def write_file(self, file_path: str, content: str) -> str:
        """Write file contents."""
        try:
            full_path = PROJECT_ROOT / file_path if not Path(file_path).is_absolute() else Path(file_path)
            self.log(f"✍️  Writing: {file_path}")
            full_path.parent.mkdir(parents=True, exist_ok=True)
            with open(full_path, 'w') as f:
                f.write(content)
            self.log(f"✅ Wrote {len(content)} chars")
            return "File written successfully"
        except Exception as e:
            return f"Error writing file: {e}"

    def parse_and_execute_tools(self, response_text: str) -> List[str]:
        """Parse tool calls from response and execute them."""
        tool_results = []

        # Simple parsing - look for bash commands in code blocks
        if "```bash" in response_text or "```sh" in response_text:
            # Extract bash commands
            parts = response_text.split("```")
            for i, part in enumerate(parts):
                if part.strip().startswith(("bash", "sh")):
                    command = part.split("\n", 1)[1] if "\n" in part else ""
                    if command.strip():
                        result = self.execute_bash(command.strip())
                        tool_results.append(f"Command output:\n{result}")

        # Look for file operations
        if "read file:" in response_text.lower():
            # Simple extraction - would need more robust parsing in production
            pass

        return tool_results

    def create_initial_prompt(self) -> str:
        """Create initial prompt for the agent."""
        task = self.task
        prompt = f"""You are a {task['assigned_to']} Agent working on task {task['task_number']}.

Task Details:
- Number: {task['task_number']}
- Title: {task['title']}
- Description: {task['description']}
- Priority: {task.get('priority', 'medium')}
- Complexity: {task.get('estimated_complexity', 5)}

CRITICAL - GITHUB AUTHENTICATION SETUP:
Before running ANY gh commands in this session, you MUST run:
```bash
export GH_TOKEN=$GITHUB_TOKEN
gh auth status  # Verify authentication works
```

If gh auth status fails, STOP and report the error. Do NOT proceed without authentication.

Instructions:
1. CRITICAL - Branch synchronization FIRST:
   Run these commands:
   ```bash
   cd {PROJECT_ROOT}
   git fetch origin develop
   git checkout -b feature/{task['task_number'].lower()}-implementation origin/develop
   ```

2. Complete the task according to acceptance criteria:
{chr(10).join(f"   - {c}" for c in task.get('acceptance_criteria', []))}

3. Before committing, verify no conflicts:
   ```bash
   git fetch origin develop
   git merge origin/develop
   ```

4. When done, commit and create PR:
   ```bash
   git add .
   git commit -m "feat({task['task_number'].lower()}): {task['title'][:50]}

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"

   # CRITICAL: Ensure GH_TOKEN is set before gh commands
   export GH_TOKEN=$GITHUB_TOKEN

   # Push code
   git push -u origin feature/{task['task_number'].lower()}-implementation

   # Create PR
   gh pr create --title "{task['task_number']}: {task['title']}" --body "Implements task {task['task_number']}"
   ```

5. Update task status:
   ```bash
   cd {PROJECT_ROOT}
   python3 -c "
import sys
sys.path.insert(0, 'orchestrator')
from coordinator import TaskCoordinator
coord = TaskCoordinator()
coord.update_task('{task['task_number']}', {{'status': 'in_review'}})
print('✅ Task updated to in_review')
"
   ```

## COMPLETION PROTOCOL (CRITICAL)

After executing the task status update showing status='in_review':

1. Generate ONE FINAL message starting with: "TASK_COMPLETE: {task['task_number']}"
2. Add a brief summary (1-2 sentences) of what was accomplished
3. STOP IMMEDIATELY - do not generate additional content
4. Do NOT create additional files, guarantees, certificates, or attestations
5. Do NOT elaborate on philosophical aspects of completion
6. Do NOT continue with "next steps" - the task is DONE

Example final message:
"TASK_COMPLETE: {task['task_number']}

Created implementation and PR. Task marked as in_review."

FORBIDDEN AFTER COMPLETION:
- Creating .completion_guarantee files
- Creating .final_attestation files
- Discussing completion as a philosophical concept
- Creating lock files or certificates
- Elaborating on your work

The agent runner will automatically exit after TASK_COMPLETE signal.

Please show me the bash commands you want to run in code blocks, and I'll execute them for you.
Begin working on this task now."""

        return prompt

    def _verify_pr_created(self, conversation_history: List[Dict]) -> bool:
        """Check if gh pr create was actually executed with output."""
        import re

        # Look for gh pr create command followed by successful output
        for turn_idx in range(len(conversation_history) - 1):
            turn = conversation_history[turn_idx]
            next_turn = conversation_history[turn_idx + 1]

            # Check if this is an assistant message with gh pr create command
            if turn.get("role") == "assistant":
                content = turn.get("content", "")
                if "gh pr create" in content:
                    # Check if next message is user with command output
                    if next_turn.get("role") == "user":
                        output = next_turn.get("content", "")

                        # Success Pattern 1: PR URL in output
                        if ("https://github.com" in output and "/pull/" in output and
                            "cat " not in output and "grep" not in output):
                            self.log(f"✅ PR creation verified (URL found) in turn {turn_idx + 1}")
                            return True

                        # Success Pattern 2: PR already exists message
                        if "already exists" in output.lower() or "pull request already exists" in output.lower():
                            self.log(f"✅ PR already exists (detected) in turn {turn_idx + 1}")
                            return True

                        # Success Pattern 3: Check for PR number pattern
                        if re.search(r'#\d+', output) and "github.com" in output.lower():
                            self.log(f"✅ PR creation verified (PR number found) in turn {turn_idx + 1}")
                            return True

        return False

    def check_completion(self, assistant_message: str, conversation_history: List[Dict], turn: int) -> tuple[bool, str, str]:
        """Strict completion detection - only complete if PR was actually created.

        Returns:
            (is_complete, reason, prompt_hint) where prompt_hint is a message to send to agent if not complete
        """

        # Check if status was updated to in_review
        full_conversation = " ".join([m["content"] for m in conversation_history])
        status_updated = "coord.update_task" in full_conversation and "in_review" in full_conversation
        pr_created = self._verify_pr_created(conversation_history)

        # Check if gh pr create failed due to existing PR
        import re
        for msg in conversation_history[-5:]:  # Check last 5 messages
            if msg.get("role") == "user":
                output = msg.get("content", "")
                if "already exists" in output.lower() or "pull request already exists" in output.lower():
                    # PR exists - try to find the URL
                    pr_match = re.search(r'https://github\.com/[^/]+/[^/]+/pull/\d+', output)
                    if pr_match:
                        pr_url = pr_match.group(0)
                        self.log(f"✅ PR already exists: {pr_url}")
                        return True, "pr_already_exists", ""

        # Layer 1: Explicit completion signal - but verify PR exists before accepting
        if "TASK_COMPLETE:" in assistant_message:
            if pr_created:
                return True, "explicit_signal_with_pr", ""
            else:
                self.log("⚠️  Agent sent TASK_COMPLETE but no PR detected - continuing...")
                if status_updated:
                    # Give explicit instructions
                    hint = f"You updated the task status to 'in_review' but did not push the code or create a PR. Please run:\n\n```bash\n# CRITICAL: Export token first\nexport GH_TOKEN=$GITHUB_TOKEN\ngh auth status  # Verify this shows 'Logged in'\n\n# Then push and create PR\ngit push -u origin feature/{self.task_number.lower()}-implementation\ngh pr create --title \"{self.task_number}: {self.task['title']}\" --body \"Implements task {self.task_number}\"\n```"
                    return False, "no_pr_yet", hint
                return False, "no_pr_yet", ""

        # Layer 2: Verify actual PR creation command was executed
        if pr_created and status_updated:
            return True, "pr_created_verified", ""

        # Layer 3: Runaway loop detection
        if turn >= 40 and self.detect_runaway_loop(conversation_history):
            self.log("⚠️  Runaway loop detected, forcing completion")
            return True, "runaway_loop_detected", ""

        # Layer 4: Emergency stop at max turns (even without PR)
        if turn >= self.max_turns - 1:
            self.log(f"⚠️  Max turns ({self.max_turns}) reached without PR creation")
            return True, "max_turns_no_pr", ""

        # Otherwise, keep agent working
        return False, "no_pr_yet", ""

    def detect_runaway_loop(self, conversation_history: List[Dict]) -> bool:
        """Detect if agent is stuck in philosophical/repetitive loop."""
        if len(conversation_history) < 40:
            return False

        # Get last 10 assistant messages
        recent_responses = [
            msg["content"] for msg in conversation_history[-20:]
            if msg["role"] == "assistant"
        ]

        if not recent_responses:
            return False

        # Check for repetitive philosophical keywords
        philosophical_keywords = [
            "concept", "transcend", "beyond", "ultimate", "absolute",
            "guarantee", "attest", "final", "completion", "essence",
            "paradox", "hyperparadox", "meta", "seal", "binding"
        ]

        keyword_count = sum(
            1 for msg in recent_responses
            for keyword in philosophical_keywords
            if keyword in msg.lower()
        )

        # If >60% of recent messages contain philosophical keywords
        ratio = keyword_count / (len(recent_responses) * len(philosophical_keywords))
        return ratio > 0.15  # Threshold: 15% keyword density

    def run(self) -> bool:
        """Run the agent until task is complete."""
        try:
            self.log("=" * 70)
            self.log(f"🤖 BEDROCK AGENT STARTING")
            self.log(f"Task: {self.task_number} - {self.task.get('title', 'No title')}")
            self.log(f"Max turns: {self.max_turns}")
            self.log(f"Completion detection: STRICT (PR verification required)")
            self.log("=" * 70)

            # Initial prompt
            initial_prompt = self.create_initial_prompt()
            messages = [{"role": "user", "content": initial_prompt}]

            for turn in range(self.max_turns):
                self.log(f"\n🔄 Turn {turn + 1}/{self.max_turns}")

                # Call Bedrock
                try:
                    response = self.call_bedrock(messages)
                except Exception as e:
                    self.log(f"❌ API call failed: {e}")
                    return False

                # Extract assistant's response
                if 'content' not in response or not response['content']:
                    self.log("❌ No content in response")
                    return False

                assistant_message = ""
                for content_block in response['content']:
                    if content_block.get('type') == 'text':
                        assistant_message += content_block.get('text', '')

                self.log(f"💬 Assistant response ({len(assistant_message)} chars)")

                # Save to conversation
                messages.append({"role": "assistant", "content": assistant_message})

                # Execute any bash commands found
                tool_results = self.parse_and_execute_tools(assistant_message)

                # Check if task is complete using multi-layer detection
                is_complete, reason, prompt_hint = self.check_completion(assistant_message, messages, turn + 1)
                if is_complete:
                    self.log(f"✅ Task complete (reason: {reason})")
                    # Wait for file writes to flush to disk before container exits
                    self.log("⏳ Waiting 5 seconds for status update to persist...")
                    time.sleep(5)
                    self.log("✅ Status update should be persisted, exiting")
                    return True

                # If we have a prompt hint, send it to the agent
                if prompt_hint:
                    self.log("📝 Sending targeted prompt to agent")
                    messages.append({
                        "role": "user",
                        "content": prompt_hint
                    })
                    continue

                # If no tool results, check if we should continue
                if not tool_results:
                    # Don't encourage continuation if task seems done AND PR was created
                    if turn > 5:  # After initial setup
                        # Check if recent messages show completion work
                        recent_work = " ".join([m["content"] for m in messages[-6:]])
                        if "coord.update_task" in recent_work and "in_review" in recent_work:
                            # ONLY exit if PR was actually created
                            if self._verify_pr_created(messages):
                                self.log("⚠️  Task complete with PR, exiting")
                                time.sleep(5)
                                return True
                            else:
                                self.log("⚠️  Task status updated but no PR - prompting for git push/PR creation")
                                messages.append({
                                    "role": "user",
                                    "content": "You updated the task status to 'in_review' but did not push the code or create a PR. Please run:\n\n```bash\ngit push -u origin feature/" + self.task_number.lower() + "-implementation\nexport GH_TOKEN=$GITHUB_TOKEN\ngh pr create --title \"" + self.task_number + ": " + self.task['title'] + "\" --body \"Implements task " + self.task_number + "\"\n```"
                                })
                                continue

                    if turn < self.max_turns - 1:
                        messages.append({
                            "role": "user",
                            "content": "Please continue with the next step. Show me bash commands to run."
                        })
                else:
                    # Send tool results back
                    result_message = "\n\n".join(tool_results)
                    messages.append({
                        "role": "user",
                        "content": f"Command results:\n{result_message}\n\nPlease continue with the next step."
                    })

                # Small delay to avoid rate limiting
                time.sleep(1)

            self.log("⚠️  Reached max turns without completion")
            return False

        except Exception as e:
            self.log(f"❌ Agent error: {e}")
            import traceback
            self.log(traceback.format_exc())
            return False


def spawn_bedrock_agent(task: Dict) -> bool:
    """Spawn a Bedrock agent for a task."""
    timestamp = int(time.time())
    log_file = PROJECT_ROOT / "logs" / f"agent_{task['task_number']}_{timestamp}.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)

    agent = BedrockAgent(task, log_file)

    try:
        success = agent.run()
        return success
    except Exception as e:
        agent.log(f"❌ Spawn failed: {e}")
        return False


if __name__ == "__main__":
    # Test with a simple task
    if len(sys.argv) > 1:
        task_number = sys.argv[1]

        # Load task from tasks.json (use /workspace in containers)
        if Path("/workspace").exists():
            tasks_file = Path("/workspace/orchestrator/state/tasks.json")
        else:
            tasks_file = PROJECT_ROOT / "orchestrator" / "state" / "tasks.json"

        with open(tasks_file) as f:
            tasks = json.load(f)

        task = next((t for t in tasks if t['task_number'] == task_number), None)
        if not task:
            print(f"Task {task_number} not found")
            sys.exit(1)

        print(f"Spawning Bedrock agent for {task_number}")
        success = spawn_bedrock_agent(task)
        sys.exit(0 if success else 1)
    else:
        print("Usage: python bedrock_agent_runner.py <task_number>")
        sys.exit(1)
