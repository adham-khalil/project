# Ensuring Agents Use GitHub Properly

## Current Status ✅

The agents ARE actively using GitHub! Verified by:

1. **Pull Request Created**: PR #1 by PM agent
2. **Branches Pushed**: feature/ARCH-002-api-contract, feature/PM-001-project-kickoff
3. **Proper Git Workflow**: Feature branches → Commits → Push → PR

## How It Works

### Agent Workflow
Each agent follows this GitHub workflow:

```bash
1. git checkout develop
2. git pull origin develop
3. git checkout -b feature/[TASK]-description
4. [Create/modify files]
5. git add .
6. git commit -m "feat: description"
7. git push -u origin feature/[TASK]-description
8. gh pr create --base develop --title "..." --body "..."
```

### Verification Methods

#### 1. Check Remote Branches
```bash
git fetch origin
git branch -r
```

#### 2. List Pull Requests
```bash
gh pr list --state all
```

#### 3. View Specific PR
```bash
gh pr view [NUMBER]
```

#### 4. Check Recent Commits on GitHub
```bash
gh api repos/adham-khalil/pdr-agentic/commits --jq '.[] | "\(.sha[:7]) \(.commit.message)"'
```

#### 5. Run Verification Script
```bash
python orchestrator/verify_github.py
```

## Monitoring Agent GitHub Activity

### Real-time Monitoring
```bash
# Watch GitHub activity
watch -n 10 "gh pr list && echo '---' && git branch -r"

# Monitor agent progress
watch -n 10 python orchestrator/verify_github.py
```

### Check Agent Outputs
```bash
# Check if agents are pushing
tail -f /tmp/claude/-home-adham-pdr-agentic/tasks/*.output | grep -i "push\|pr create\|github"
```

## Ensuring Agents Push to GitHub

### Agent Prompts Must Include:

1. **Explicit Push Instructions**
   ```bash
   git push -u origin feature/[BRANCH-NAME]
   ```

2. **PR Creation Command**
   ```bash
   gh pr create --base develop \
     --head feature/[BRANCH-NAME] \
     --title "feat: [Title]" \
     --body "[Description]"
   ```

3. **Task Status Update**
   - Update tasks.json with:
     - `"status": "in_review"`
     - `"branch_name": "feature/..."`
     - `"pr_url": "https://github.com/..."`
     - `"commit_shas": ["..."]`

### Common Issues & Solutions

#### Issue: Agent doesn't push
**Solution**: Check agent output for errors:
```bash
tail -100 /tmp/claude/-home-adham-pdr-agentic/tasks/[AGENT_ID].output | grep -i error
```

#### Issue: PR not created
**Solution**: Verify gh CLI authentication:
```bash
gh auth status
gh auth login
```

#### Issue: Branch not on remote
**Solution**: Agent may still be working. Wait for completion notification.

## Best Practices

### 1. Run Verification After Agent Spawning
```bash
# Wait 5-10 minutes
sleep 300
python orchestrator/verify_github.py
```

### 2. Check PR Quality
```bash
gh pr view [NUMBER]
gh pr diff [NUMBER]
gh pr checks [NUMBER]
```

### 3. Monitor Task Status
```bash
python orchestrator/main.py
```

### 4. Automated Monitoring Loop
```bash
python orchestrator/auto_runner.py --interval 30
```

## Success Indicators

✅ **Agent is using GitHub properly when:**
- Feature branch appears in `git branch -r`
- PR is created and visible in `gh pr list`
- Commit appears on GitHub web interface
- Task status updated to "in_review" with pr_url
- Files visible in PR diff on GitHub

## Troubleshooting

### Agent completed but no PR
1. Check agent output file for errors
2. Verify gh CLI is working: `gh auth status`
3. Check if commits exist: `git log feature/[BRANCH]`
4. Manually push if needed: `git push -u origin feature/[BRANCH]`
5. Manually create PR: `gh pr create`

### PR created but empty
1. Check if agent committed files: `git log feature/[BRANCH]`
2. Verify files were added: `git diff develop..feature/[BRANCH]`
3. Check for .gitignore issues

### Authentication Issues
```bash
# Re-authenticate gh CLI
gh auth login

# Check git remote
git remote -v

# Test push access
git push origin develop --dry-run
```

## Automation Enhancements

### Future Improvements:
1. **Webhook monitoring**: Listen for GitHub push/PR events
2. **Status badges**: Auto-update task status from GitHub webhooks
3. **PR auto-merge**: Merge approved PRs automatically
4. **Conflict detection**: Alert when PRs have conflicts
5. **CI/CD integration**: Run tests on each PR

## Current Metrics

Run this to see current GitHub usage:
```bash
python orchestrator/verify_github.py
```

Expected output:
- Remote branches pushed: ✅
- Pull requests created: ✅
- Recent commits on GitHub: ✅
- Task status updated: ✅
