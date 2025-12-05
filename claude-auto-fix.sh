#!/bin/bash

# Claude Code Auto-Fix Script
# Automatically clones repos, identifies issues, applies fixes, and creates PRs

set -e

# Configuration
CLAUDE_CODE_CLI="claude-code"
WORK_DIR="/tmp/claude-auto-fix"
LOG_FILE="/tmp/claude-auto-fix.log"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo -e "${BLUE}[$(date '+%Y-%m-%d %H:%M:%S')]${NC} $1" | tee -a "$LOG_FILE"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1" | tee -a "$LOG_FILE"
    exit 1
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1" | tee -a "$LOG_FILE"
}

warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1" | tee -a "$LOG_FILE"
}

# Help function
show_help() {
    cat << EOF
Claude Code Auto-Fix Script

Usage: $0 [OPTIONS] <repository_url> [issue_description]

OPTIONS:
    -h, --help          Show this help message
    -w, --work-dir DIR  Working directory (default: /tmp/claude-auto-fix)
    -b, --branch NAME   Branch name for the fix (auto-generated if not provided)
    -d, --dry-run       Show what would be done without executing
    -f, --force         Force overwrite existing work directory
    -t, --timeout SEC   Timeout for Claude operations (default: 300)

ARGUMENTS:
    repository_url      GitHub repository URL (https://github.com/user/repo.git)
    issue_description   Optional description of the issue to fix

EXAMPLES:
    # Auto-detect and fix issues
    $0 https://github.com/user/repo.git

    # Fix specific issue
    $0 https://github.com/user/repo.git "Fix SQLAlchemy deprecation warnings"

    # Custom branch and work directory
    $0 -w /tmp/my-fixes -b fix-security-issues https://github.com/user/repo.git

ENVIRONMENT VARIABLES:
    GITHUB_TOKEN        GitHub token for authentication
    CLAUDE_API_KEY      Claude API key (if using API directly)

EOF
}

# Parse command line arguments
WORK_DIR_CUSTOM=""
BRANCH_NAME=""
DRY_RUN=false
FORCE=false
TIMEOUT=300

while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -w|--work-dir)
            WORK_DIR_CUSTOM="$2"
            shift 2
            ;;
        -b|--branch)
            BRANCH_NAME="$2"
            shift 2
            ;;
        -d|--dry-run)
            DRY_RUN=true
            shift
            ;;
        -f|--force)
            FORCE=true
            shift
            ;;
        -t|--timeout)
            TIMEOUT="$2"
            shift 2
            ;;
        -*)
            error "Unknown option: $1"
            ;;
        *)
            if [ -z "$REPO_URL" ]; then
                REPO_URL="$1"
            else
                ISSUE_DESCRIPTION="$1"
            fi
            shift
            ;;
    esac
done

# Validate arguments
if [ -z "$REPO_URL" ]; then
    error "Repository URL is required. Use -h for help."
fi

# Use custom work directory if provided
if [ -n "$WORK_DIR_CUSTOM" ]; then
    WORK_DIR="$WORK_DIR_CUSTOM"
fi

# Extract repo name from URL
REPO_NAME=$(basename "$REPO_URL" .git)
REPO_DIR="$WORK_DIR/$REPO_NAME"

# Check prerequisites
check_prerequisites() {
    log "Checking prerequisites..."
    
    # Check if git is installed
    if ! command -v git &> /dev/null; then
        error "git is not installed or not in PATH"
    fi
    
    # Check if gh CLI is installed
    if ! command -v gh &> /dev/null; then
        error "GitHub CLI (gh) is not installed or not in PATH"
    fi
    
    # Check if Claude Code CLI is available
    if ! command -v "$CLAUDE_CODE_CLI" &> /dev/null; then
        error "Claude Code CLI is not installed or not in PATH"
    fi
    
    # Check GitHub authentication
    if ! gh auth status &> /dev/null; then
        error "GitHub CLI is not authenticated. Run 'gh auth login'"
    fi
    
    success "Prerequisites check passed"
}

# Setup work environment
setup_environment() {
    log "Setting up work environment..."
    
    # Remove existing directory if force flag is set
    if [ -d "$WORK_DIR" ] && [ "$FORCE" = true ]; then
        warning "Removing existing work directory: $WORK_DIR"
        rm -rf "$WORK_DIR"
    fi
    
    # Create work directory
    mkdir -p "$WORK_DIR"
    cd "$WORK_DIR"
    
    success "Work environment setup complete"
}

# Clone repository
clone_repository() {
    log "Cloning repository: $REPO_URL"
    
    if [ -d "$REPO_DIR" ]; then
        if [ "$FORCE" = false ]; then
            error "Repository directory already exists: $REPO_DIR. Use --force to overwrite."
        fi
        rm -rf "$REPO_DIR"
    fi
    
    if [ "$DRY_RUN" = true ]; then
        log "DRY RUN: Would clone $REPO_URL to $REPO_DIR"
        return
    fi
    
    git clone "$REPO_URL" "$REPO_DIR"
    cd "$REPO_DIR"
    
    # Ensure we're on the default branch
    DEFAULT_BRANCH=$(git remote show origin | sed -n '/HEAD branch/s/.*: //p')
    git checkout "$DEFAULT_BRANCH"
    
    success "Repository cloned successfully"
}

# Analyze repository for issues
analyze_repository() {
    log "Analyzing repository for issues..."
    
    if [ "$DRY_RUN" = true ]; then
        log "DRY RUN: Would analyze repository for issues"
        return
    fi
    
    cd "$REPO_DIR"
    
    # Create analysis prompt
    local analysis_prompt=""
    if [ -n "$ISSUE_DESCRIPTION" ]; then
        analysis_prompt="Please analyze this codebase and fix the following issue: $ISSUE_DESCRIPTION"
    else
        analysis_prompt="Please analyze this codebase for common issues such as:
- Security vulnerabilities
- Deprecated API usage
- Type errors
- Linting violations
- Performance issues
- SQLAlchemy deprecation warnings
- GraphQL type mismatches
- Outdated dependencies

Identify the most critical issues and provide fixes."
    fi
    
    # Use Claude Code to analyze and fix issues
    log "Running Claude Code analysis..."
    
    # Create a script that Claude Code will execute
    cat > claude_analysis.md << EOF
# Automated Code Analysis and Fix Request

## Task
$analysis_prompt

## Instructions
1. Scan the entire codebase for issues
2. Prioritize critical issues (security, breaking changes, errors)
3. Implement fixes for identified issues
4. Ensure all changes are tested and don't break existing functionality
5. Create appropriate commit messages for the changes

## Expected Output
- List of issues found
- Fixes applied
- Any remaining issues that need manual review

Please start by exploring the codebase structure and identifying issues.
EOF
    
    success "Repository analysis setup complete"
}

# Run Claude Code to fix issues
run_claude_fixes() {
    log "Running Claude Code to fix issues..."
    
    if [ "$DRY_RUN" = true ]; then
        log "DRY RUN: Would run Claude Code to fix issues"
        return
    fi
    
    cd "$REPO_DIR"
    
    # Start Claude Code session
    log "Starting Claude Code session..."
    
    # Use timeout to prevent hanging
    timeout "$TIMEOUT" "$CLAUDE_CODE_CLI" --non-interactive < claude_analysis.md || {
        warning "Claude Code session timed out or encountered an error"
        return 1
    }
    
    success "Claude Code fixes completed"
}

# Create branch and commit changes
create_branch_and_commit() {
    log "Creating branch and committing changes..."
    
    if [ "$DRY_RUN" = true ]; then
        log "DRY RUN: Would create branch and commit changes"
        return
    fi
    
    cd "$REPO_DIR"
    
    # Check if there are any changes
    if git diff --quiet && git diff --cached --quiet; then
        warning "No changes detected. Nothing to commit."
        return 1
    fi
    
    # Generate branch name if not provided
    if [ -z "$BRANCH_NAME" ]; then
        TIMESTAMP=$(date '+%Y%m%d_%H%M%S')
        BRANCH_NAME="claude-auto-fix-$TIMESTAMP"
    fi
    
    # Create and switch to new branch
    git checkout -b "$BRANCH_NAME"
    
    # Stage all changes
    git add .
    
    # Create commit message
    local commit_message="Automated fixes by Claude Code

$(git diff --cached --name-only | head -10)

🤖 Generated with Claude Code Auto-Fix Script
Co-Authored-By: Claude <noreply@anthropic.com>"
    
    # Commit changes
    git commit -m "$commit_message"
    
    success "Changes committed to branch: $BRANCH_NAME"
}

# Push changes and create PR
create_pull_request() {
    log "Creating pull request..."
    
    if [ "$DRY_RUN" = true ]; then
        log "DRY RUN: Would push changes and create pull request"
        return
    fi
    
    cd "$REPO_DIR"
    
    # Push branch to origin
    git push -u origin "$BRANCH_NAME"
    
    # Generate PR title and description
    local pr_title="Automated code fixes by Claude"
    local pr_body="## Summary
Automated fixes applied by Claude Code Auto-Fix Script

## Changes Made
$(git show --name-only --pretty=format:"" HEAD | sed 's/^/- /')

## Issues Addressed
$(if [ -n "$ISSUE_DESCRIPTION" ]; then echo "- $ISSUE_DESCRIPTION"; else echo "- Various code quality and compatibility issues"; fi)

## Review Notes
- All changes were generated automatically by Claude
- Please review carefully before merging
- Run tests to ensure no regressions

🤖 Generated with Claude Code Auto-Fix Script"
    
    # Create pull request
    local pr_url
    pr_url=$(gh pr create --title "$pr_title" --body "$pr_body")
    
    success "Pull request created: $pr_url"
    echo -e "\n${GREEN}✅ Auto-fix complete!${NC}"
    echo -e "📎 PR URL: $pr_url"
    echo -e "🌿 Branch: $BRANCH_NAME"
}

# Cleanup function
cleanup() {
    if [ "$DRY_RUN" = false ] && [ -d "$WORK_DIR" ]; then
        log "Cleaning up work directory..."
        # Only remove if it was created by this script
        if [[ "$WORK_DIR" == /tmp/claude-auto-fix* ]]; then
            rm -rf "$WORK_DIR"
        fi
    fi
}

# Main execution
main() {
    log "Starting Claude Code Auto-Fix Script"
    log "Repository: $REPO_URL"
    log "Work Directory: $WORK_DIR"
    
    # Set up cleanup trap
    trap cleanup EXIT
    
    # Execute steps
    check_prerequisites
    setup_environment
    clone_repository
    analyze_repository
    
    if run_claude_fixes; then
        if create_branch_and_commit; then
            create_pull_request
        else
            warning "No changes to commit. Exiting."
        fi
    else
        error "Claude Code fixes failed"
    fi
    
    success "Auto-fix script completed successfully"
}

# Run main function
main "$@"