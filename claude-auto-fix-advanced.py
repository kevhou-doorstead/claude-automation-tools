#!/usr/bin/env python3
"""
Claude Code Auto-Fix Script (Advanced Version)
Automatically clones repos, identifies issues, applies fixes, and creates PRs using Claude Code CLI
"""

import os
import sys
import subprocess
import tempfile
import argparse
import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from urllib.parse import urlparse

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('/tmp/claude-auto-fix.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class Colors:
    RED = '\033[0;31m'
    GREEN = '\033[0;32m'
    YELLOW = '\033[1;33m'
    BLUE = '\033[0;34m'
    NC = '\033[0m'  # No Color

class ClaudeAutoFix:
    def __init__(self, config: Dict[str, Any]):
        self.repo_url = config['repo_url']
        self.issue_description = config.get('issue_description')
        self.work_dir = config.get('work_dir', '/tmp/claude-auto-fix')
        self.branch_name = config.get('branch_name')
        self.dry_run = config.get('dry_run', False)
        self.force = config.get('force', False)
        self.timeout = config.get('timeout', 600)
        
        # Extract repo name
        parsed_url = urlparse(self.repo_url)
        self.repo_name = Path(parsed_url.path).stem
        self.repo_dir = Path(self.work_dir) / self.repo_name
        
        # Issue detection patterns
        self.issue_patterns = {
            'sqlalchemy_deprecation': {
                'pattern': 'RemovedIn20Warning',
                'description': 'SQLAlchemy 2.0 deprecation warnings',
                'fix_prompt': '''
Analyze the codebase for SQLAlchemy deprecation warnings, specifically:
1. String-based row access (use row._mapping instead)
2. Deprecated query methods
3. Legacy ORM patterns
Fix all SQLAlchemy 2.0 compatibility issues.
'''
            },
            'graphql_type_errors': {
                'pattern': 'Float cannot represent non numeric value',
                'description': 'GraphQL type mismatch errors',
                'fix_prompt': '''
Fix GraphQL type errors by:
1. Converting string values to appropriate numeric types
2. Adding proper type validation
3. Ensuring schema compatibility
'''
            },
            'security_vulnerabilities': {
                'pattern': 'CVE-|vulnerability|security',
                'description': 'Security vulnerabilities',
                'fix_prompt': '''
Scan for and fix security vulnerabilities:
1. Outdated dependencies
2. Insecure code patterns
3. Authentication/authorization issues
4. Input validation problems
'''
            },
            'linting_errors': {
                'pattern': 'SyntaxError|IndentationError|NameError',
                'description': 'Python linting and syntax errors',
                'fix_prompt': '''
Fix Python linting and syntax errors:
1. Syntax errors
2. Import errors
3. Unused variables
4. PEP 8 violations
'''
            },
            'typescript_errors': {
                'pattern': 'error TS|Type.*is not assignable',
                'description': 'TypeScript type errors',
                'fix_prompt': '''
Fix TypeScript errors:
1. Type mismatches
2. Missing type definitions
3. Interface compliance issues
4. Generic type problems
'''
            }
        }

    def log_info(self, message: str):
        logger.info(f"{Colors.BLUE}[INFO]{Colors.NC} {message}")
    
    def log_success(self, message: str):
        logger.info(f"{Colors.GREEN}[SUCCESS]{Colors.NC} {message}")
    
    def log_warning(self, message: str):
        logger.warning(f"{Colors.YELLOW}[WARNING]{Colors.NC} {message}")
    
    def log_error(self, message: str):
        logger.error(f"{Colors.RED}[ERROR]{Colors.NC} {message}")

    def run_command(self, command: List[str], cwd: Optional[Path] = None, capture_output: bool = True) -> subprocess.CompletedProcess:
        """Run a shell command with proper error handling."""
        try:
            result = subprocess.run(
                command,
                cwd=cwd or Path.cwd(),
                capture_output=capture_output,
                text=True,
                timeout=self.timeout
            )
            return result
        except subprocess.TimeoutExpired:
            self.log_error(f"Command timed out after {self.timeout} seconds: {' '.join(command)}")
            raise
        except subprocess.CalledProcessError as e:
            self.log_error(f"Command failed: {' '.join(command)}\nError: {e.stderr}")
            raise

    def check_prerequisites(self) -> bool:
        """Check if all required tools are installed."""
        self.log_info("Checking prerequisites...")
        
        required_tools = ['git', 'gh', 'claude-code']
        missing_tools = []
        
        for tool in required_tools:
            try:
                subprocess.run([tool, '--version'], capture_output=True, check=True)
            except (subprocess.CalledProcessError, FileNotFoundError):
                missing_tools.append(tool)
        
        if missing_tools:
            self.log_error(f"Missing required tools: {', '.join(missing_tools)}")
            return False
        
        # Check GitHub authentication
        try:
            self.run_command(['gh', 'auth', 'status'])
        except subprocess.CalledProcessError:
            self.log_error("GitHub CLI is not authenticated. Run 'gh auth login'")
            return False
        
        self.log_success("Prerequisites check passed")
        return True

    def setup_environment(self):
        """Setup the working environment."""
        self.log_info("Setting up work environment...")
        
        # Remove existing directory if force flag is set
        if self.repo_dir.exists() and self.force:
            self.log_warning(f"Removing existing work directory: {self.repo_dir}")
            shutil.rmtree(self.repo_dir)
        
        # Create work directory
        self.repo_dir.parent.mkdir(parents=True, exist_ok=True)
        
        self.log_success("Work environment setup complete")

    def clone_repository(self):
        """Clone the repository."""
        self.log_info(f"Cloning repository: {self.repo_url}")
        
        if self.repo_dir.exists():
            if not self.force:
                raise Exception(f"Repository directory already exists: {self.repo_dir}. Use --force to overwrite.")
            shutil.rmtree(self.repo_dir)
        
        if self.dry_run:
            self.log_info(f"DRY RUN: Would clone {self.repo_url} to {self.repo_dir}")
            return
        
        self.run_command(['git', 'clone', self.repo_url, str(self.repo_dir)])
        
        # Switch to default branch
        result = self.run_command(['git', 'remote', 'show', 'origin'], cwd=self.repo_dir)
        default_branch = None
        for line in result.stdout.split('\n'):
            if 'HEAD branch:' in line:
                default_branch = line.split(':')[1].strip()
                break
        
        if default_branch:
            self.run_command(['git', 'checkout', default_branch], cwd=self.repo_dir)
        
        self.log_success("Repository cloned successfully")

    def detect_issues(self) -> List[Dict[str, str]]:
        """Analyze the repository to detect issues."""
        self.log_info("Detecting issues in repository...")
        
        if self.dry_run:
            self.log_info("DRY RUN: Would detect issues")
            return []
        
        detected_issues = []
        
        # Search for known issue patterns
        for issue_type, config in self.issue_patterns.items():
            pattern = config['pattern']
            
            try:
                # Use ripgrep for fast searching
                result = self.run_command([
                    'rg', pattern, '--type-add', 'code:*.{py,js,ts,jsx,tsx}', 
                    '--type', 'code', '--count-matches'
                ], cwd=self.repo_dir)
                
                if result.returncode == 0 and result.stdout.strip():
                    detected_issues.append({
                        'type': issue_type,
                        'description': config['description'],
                        'fix_prompt': config['fix_prompt']
                    })
                    self.log_info(f"Detected: {config['description']}")
            except subprocess.CalledProcessError:
                # Pattern not found, continue
                continue
        
        # If specific issue description provided, add it
        if self.issue_description:
            detected_issues.append({
                'type': 'custom',
                'description': self.issue_description,
                'fix_prompt': f"Please fix the following issue: {self.issue_description}"
            })
        
        self.log_success(f"Detected {len(detected_issues)} issue types")
        return detected_issues

    def generate_fix_prompt(self, issues: List[Dict[str, str]]) -> str:
        """Generate a comprehensive fix prompt for Claude Code."""
        
        if not issues:
            return """
Please analyze this codebase for common issues and apply fixes for:

1. **Security & Vulnerabilities**
   - Outdated dependencies with known vulnerabilities
   - Insecure code patterns
   - Missing input validation

2. **Code Quality & Standards**
   - Linting violations (Python: flake8, ruff; JS/TS: ESLint)
   - Type errors and missing type annotations
   - Deprecated API usage

3. **Framework-Specific Issues**
   - SQLAlchemy 2.0 compatibility (use row._mapping instead of string indexing)
   - GraphQL type mismatches (ensure proper type conversion)
   - React/Next.js best practices

4. **Performance & Optimization**
   - Inefficient queries or algorithms
   - Memory leaks
   - Unused imports and dead code

Please prioritize critical issues first and ensure all fixes are properly tested.
"""
        
        prompt_parts = [
            "# Automated Code Fix Request\n",
            "Please analyze this codebase and fix the following identified issues:\n"
        ]
        
        for i, issue in enumerate(issues, 1):
            prompt_parts.append(f"\n## Issue {i}: {issue['description']}")
            prompt_parts.append(f"{issue['fix_prompt']}")
        
        prompt_parts.append("""

## General Instructions
1. **Priority**: Fix critical issues (security, breaking changes) first
2. **Testing**: Ensure changes don't break existing functionality
3. **Documentation**: Update comments and docs if needed
4. **Standards**: Follow project coding standards and best practices
5. **Commits**: Create logical, well-documented commits

## Expected Output
- List of issues found and fixed
- Description of changes made
- Any issues that require manual review

Please start by exploring the codebase structure and implementing fixes.
""")
        
        return '\n'.join(prompt_parts)

    def run_claude_fixes(self, issues: List[Dict[str, str]]) -> bool:
        """Run Claude Code to apply fixes."""
        self.log_info("Running Claude Code to apply fixes...")
        
        if self.dry_run:
            self.log_info("DRY RUN: Would run Claude Code fixes")
            return True
        
        # Generate fix prompt
        fix_prompt = self.generate_fix_prompt(issues)
        
        # Create prompt file
        prompt_file = self.repo_dir / 'claude_fix_prompt.md'
        prompt_file.write_text(fix_prompt)
        
        try:
            # Run Claude Code with the prompt
            self.log_info("Starting Claude Code session...")
            
            # Use claude-code CLI with the prompt
            result = self.run_command([
                'claude-code', 
                '--non-interactive',
                '--prompt-file', str(prompt_file)
            ], cwd=self.repo_dir)
            
            if result.returncode == 0:
                self.log_success("Claude Code fixes completed successfully")
                return True
            else:
                self.log_error("Claude Code fixes failed")
                return False
                
        except subprocess.TimeoutExpired:
            self.log_warning("Claude Code session timed out")
            return False
        finally:
            # Clean up prompt file
            if prompt_file.exists():
                prompt_file.unlink()

    def create_branch_and_commit(self) -> bool:
        """Create branch and commit changes."""
        self.log_info("Creating branch and committing changes...")
        
        if self.dry_run:
            self.log_info("DRY RUN: Would create branch and commit changes")
            return True
        
        # Check if there are changes
        result = self.run_command(['git', 'status', '--porcelain'], cwd=self.repo_dir)
        if not result.stdout.strip():
            self.log_warning("No changes detected. Nothing to commit.")
            return False
        
        # Generate branch name if not provided
        if not self.branch_name:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            self.branch_name = f"claude-auto-fix-{timestamp}"
        
        # Create and switch to new branch
        self.run_command(['git', 'checkout', '-b', self.branch_name], cwd=self.repo_dir)
        
        # Stage all changes
        self.run_command(['git', 'add', '.'], cwd=self.repo_dir)
        
        # Get list of changed files
        result = self.run_command(['git', 'diff', '--cached', '--name-only'], cwd=self.repo_dir)
        changed_files = result.stdout.strip().split('\n')[:10]  # Limit to first 10 files
        
        # Create commit message
        commit_message = f"""Automated fixes by Claude Code

Files changed:
{chr(10).join(f'- {file}' for file in changed_files if file)}

🤖 Generated with Claude Code Auto-Fix Script
Co-Authored-By: Claude <noreply@anthropic.com>"""
        
        # Commit changes
        self.run_command(['git', 'commit', '-m', commit_message], cwd=self.repo_dir)
        
        self.log_success(f"Changes committed to branch: {self.branch_name}")
        return True

    def create_pull_request(self) -> Optional[str]:
        """Create a pull request with the changes."""
        self.log_info("Creating pull request...")
        
        if self.dry_run:
            self.log_info("DRY RUN: Would create pull request")
            return None
        
        # Push branch to origin
        self.run_command(['git', 'push', '-u', 'origin', self.branch_name], cwd=self.repo_dir)
        
        # Generate PR details
        pr_title = "Automated code fixes by Claude"
        
        # Get changed files
        result = self.run_command(['git', 'show', '--name-only', '--pretty=format:', 'HEAD'], cwd=self.repo_dir)
        changed_files = [f"- {file}" for file in result.stdout.strip().split('\n') if file]
        
        pr_body = f"""## Summary
Automated fixes applied by Claude Code Auto-Fix Script

## Changes Made
{chr(10).join(changed_files)}

## Issues Addressed
{f"- {self.issue_description}" if self.issue_description else "- Various code quality and compatibility issues"}

## Review Notes
- All changes were generated automatically by Claude
- Please review carefully before merging
- Run tests to ensure no regressions
- Check that linting and type checking pass

## Testing Checklist
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Linting passes
- [ ] Type checking passes
- [ ] No new security vulnerabilities

🤖 Generated with Claude Code Auto-Fix Script"""
        
        # Create pull request
        result = self.run_command([
            'gh', 'pr', 'create',
            '--title', pr_title,
            '--body', pr_body
        ], cwd=self.repo_dir)
        
        pr_url = result.stdout.strip()
        self.log_success(f"Pull request created: {pr_url}")
        return pr_url

    def cleanup(self):
        """Cleanup temporary files."""
        if not self.dry_run and self.work_dir.startswith('/tmp/claude-auto-fix'):
            try:
                shutil.rmtree(self.work_dir)
                self.log_info("Cleaned up work directory")
            except Exception as e:
                self.log_warning(f"Failed to cleanup work directory: {e}")

    def run(self) -> bool:
        """Main execution flow."""
        self.log_info("Starting Claude Code Auto-Fix")
        self.log_info(f"Repository: {self.repo_url}")
        self.log_info(f"Work Directory: {self.work_dir}")
        
        try:
            # Check prerequisites
            if not self.check_prerequisites():
                return False
            
            # Setup environment and clone repo
            self.setup_environment()
            self.clone_repository()
            
            # Detect issues
            issues = self.detect_issues()
            
            # Run Claude fixes
            if self.run_claude_fixes(issues):
                # Commit and create PR
                if self.create_branch_and_commit():
                    pr_url = self.create_pull_request()
                    
                    print(f"\n{Colors.GREEN}✅ Auto-fix completed successfully!{Colors.NC}")
                    print(f"📎 PR URL: {pr_url}")
                    print(f"🌿 Branch: {self.branch_name}")
                    return True
                else:
                    self.log_warning("No changes to commit")
                    return False
            else:
                self.log_error("Claude fixes failed")
                return False
                
        except Exception as e:
            self.log_error(f"Auto-fix failed: {e}")
            return False
        finally:
            self.cleanup()

def main():
    parser = argparse.ArgumentParser(
        description='Claude Code Auto-Fix Script - Automatically fix code issues and create PRs'
    )
    parser.add_argument('repo_url', help='GitHub repository URL')
    parser.add_argument('issue_description', nargs='?', help='Optional description of specific issue to fix')
    parser.add_argument('-w', '--work-dir', default='/tmp/claude-auto-fix', help='Working directory')
    parser.add_argument('-b', '--branch', help='Branch name for the fix')
    parser.add_argument('-d', '--dry-run', action='store_true', help='Show what would be done without executing')
    parser.add_argument('-f', '--force', action='store_true', help='Force overwrite existing work directory')
    parser.add_argument('-t', '--timeout', type=int, default=600, help='Timeout for operations in seconds')
    
    args = parser.parse_args()
    
    config = {
        'repo_url': args.repo_url,
        'issue_description': args.issue_description,
        'work_dir': args.work_dir,
        'branch_name': args.branch,
        'dry_run': args.dry_run,
        'force': args.force,
        'timeout': args.timeout
    }
    
    auto_fixer = ClaudeAutoFix(config)
    success = auto_fixer.run()
    
    sys.exit(0 if success else 1)

if __name__ == '__main__':
    main()