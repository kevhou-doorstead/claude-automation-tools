# Claude Code Auto-Fix Script

Automatically clone repositories, identify issues, apply fixes using Claude Code, and create pull requests.

## Features

- 🤖 **Automated Issue Detection**: Scans for common code issues using pattern matching
- 🔧 **Smart Fixes**: Uses Claude Code to apply intelligent fixes
- 🚀 **PR Creation**: Automatically creates well-documented pull requests
- 🔍 **Multi-Language Support**: Works with Python, JavaScript, TypeScript, and more
- 🛡️ **Safety Features**: Dry-run mode, timeout protection, rollback capability

## Installation

1. **Install Prerequisites**:
   ```bash
   # Install GitHub CLI
   brew install gh
   
   # Install Claude Code CLI
   # Follow instructions at: https://docs.anthropic.com/claude-code
   
   # Install ripgrep for fast searching
   brew install ripgrep
   ```

2. **Setup Authentication**:
   ```bash
   # GitHub authentication
   gh auth login
   
   # Claude Code authentication (if needed)
   claude-code auth
   ```

3. **Download Scripts**:
   ```bash
   # Make scripts executable
   chmod +x claude-auto-fix.sh
   chmod +x claude-auto-fix-advanced.py
   ```

## Usage

### Basic Usage

```bash
# Auto-detect and fix issues
./claude-auto-fix.sh https://github.com/user/repo.git

# Fix specific issue
./claude-auto-fix.sh https://github.com/user/repo.git "Fix SQLAlchemy deprecation warnings"

# Advanced Python version
./claude-auto-fix-advanced.py https://github.com/user/repo.git
```

### Advanced Usage

```bash
# Dry run to see what would be done
./claude-auto-fix-advanced.py --dry-run https://github.com/user/repo.git

# Custom branch name and work directory
./claude-auto-fix-advanced.py \
  --branch fix-security-issues \
  --work-dir /tmp/my-fixes \
  https://github.com/user/repo.git

# Force overwrite existing directory
./claude-auto-fix-advanced.py --force https://github.com/user/repo.git

# Set custom timeout (10 minutes)
./claude-auto-fix-advanced.py --timeout 600 https://github.com/user/repo.git
```

## Supported Issue Types

### 1. SQLAlchemy 2.0 Compatibility
- **Pattern**: `RemovedIn20Warning`
- **Fixes**: String-based row access, deprecated query methods
- **Example**: `row["column"]` → `dict(row._mapping)["column"]`

### 2. GraphQL Type Errors
- **Pattern**: `Float cannot represent non numeric value`
- **Fixes**: Type conversion, input validation
- **Example**: `deposit: "3000"` → `deposit: parseFloat("3000")`

### 3. Security Vulnerabilities
- **Pattern**: `CVE-`, security warnings
- **Fixes**: Dependency updates, secure patterns
- **Note**: Requires manual review for critical fixes

### 4. Linting Violations
- **Pattern**: Syntax errors, unused imports
- **Fixes**: Code formatting, cleanup
- **Example**: Remove unused imports, fix indentation

### 5. TypeScript Errors
- **Pattern**: Type assignment errors
- **Fixes**: Type annotations, interface compliance
- **Example**: Add missing type definitions

## Command Line Options

### Bash Script (`claude-auto-fix.sh`)
```
Options:
  -h, --help          Show help message
  -w, --work-dir DIR  Working directory (default: /tmp/claude-auto-fix)
  -b, --branch NAME   Branch name for the fix
  -d, --dry-run       Show what would be done without executing
  -f, --force         Force overwrite existing work directory
  -t, --timeout SEC   Timeout for operations (default: 300)
```

### Python Script (`claude-auto-fix-advanced.py`)
```
Options:
  -h, --help              Show help message
  -w, --work-dir DIR      Working directory
  -b, --branch NAME       Branch name for the fix
  -d, --dry-run           Preview mode
  -f, --force             Force overwrite
  -t, --timeout SECONDS   Operation timeout
```

## Configuration

The Python version supports configuration via YAML file:

```yaml
# claude-auto-fix-config.yaml
defaults:
  work_dir: "/tmp/claude-auto-fix"
  timeout: 600
  branch_prefix: "claude-auto-fix"

repositories:
  doorstead/main:
    priority_issues: ["sqlalchemy_deprecation", "security_vulnerabilities"]
  doorstead/web-app:
    priority_issues: ["typescript_errors", "graphql_type_errors"]
```

## Examples

### Example 1: Fix SQLAlchemy Warnings
```bash
# Detect and fix SQLAlchemy 2.0 compatibility issues
./claude-auto-fix-advanced.py \
  --branch fix-sqlalchemy-deprecation \
  https://github.com/doorstead/main.git \
  "Fix SQLAlchemy 2.0 deprecation warnings"
```

### Example 2: Fix GraphQL Type Errors
```bash
# Fix GraphQL type mismatches
./claude-auto-fix-advanced.py \
  https://github.com/doorstead/web-app.git \
  "Fix GraphQL type errors for deposit field"
```

### Example 3: Security Audit
```bash
# Run security fixes (with manual review)
./claude-auto-fix-advanced.py \
  --dry-run \
  https://github.com/myorg/myapp.git \
  "Security vulnerability audit and fixes"
```

### Example 4: Batch Processing
```bash
#!/bin/bash
# Process multiple repositories
REPOS=(
  "https://github.com/org/repo1.git"
  "https://github.com/org/repo2.git"
  "https://github.com/org/repo3.git"
)

for repo in "${REPOS[@]}"; do
  echo "Processing $repo..."
  ./claude-auto-fix-advanced.py "$repo"
done
```

## Safety Features

### 1. Dry Run Mode
```bash
# Preview changes without applying them
./claude-auto-fix-advanced.py --dry-run https://github.com/user/repo.git
```

### 2. Timeout Protection
- Default 10-minute timeout prevents hanging
- Configurable via `--timeout` option
- Automatically kills stuck processes

### 3. Backup and Rollback
- Creates new branch (never modifies main/master)
- Original code remains untouched
- Easy to abandon PR if issues found

### 4. Detailed Logging
- All operations logged to `/tmp/claude-auto-fix.log`
- Comprehensive error reporting
- Audit trail for debugging

## Workflow Integration

### GitHub Actions Integration
```yaml
# .github/workflows/auto-fix.yml
name: Claude Auto-Fix
on:
  schedule:
    - cron: '0 2 * * 1'  # Weekly on Monday at 2 AM
  
jobs:
  auto-fix:
    runs-on: ubuntu-latest
    steps:
      - name: Run Claude Auto-Fix
        run: |
          ./claude-auto-fix-advanced.py \
            --dry-run \
            ${{ github.repository_url }}
```

### Continuous Monitoring
```bash
# Cron job for regular fixes
0 2 * * 1 /path/to/claude-auto-fix-advanced.py https://github.com/org/repo.git >> /var/log/auto-fix.log 2>&1
```

## Best Practices

### 1. Start with Dry Run
Always run with `--dry-run` first to preview changes:
```bash
./claude-auto-fix-advanced.py --dry-run https://github.com/user/repo.git
```

### 2. Use Specific Issue Descriptions
Provide clear, specific issue descriptions:
```bash
# Good
./claude-auto-fix-advanced.py https://github.com/user/repo.git "Fix SQLAlchemy row access deprecation warnings"

# Less specific
./claude-auto-fix-advanced.py https://github.com/user/repo.git "fix errors"
```

### 3. Review PRs Carefully
- Always review auto-generated PRs before merging
- Run tests to ensure no regressions
- Check that fixes are appropriate and safe

### 4. Monitor for Patterns
- Track which issues occur frequently
- Update detection patterns based on findings
- Improve fix prompts over time

## Troubleshooting

### Common Issues

1. **Command Not Found**
   ```bash
   # Ensure tools are installed and in PATH
   which gh claude-code rg
   ```

2. **Authentication Errors**
   ```bash
   # Re-authenticate with GitHub
   gh auth login --refresh
   ```

3. **Timeout Issues**
   ```bash
   # Increase timeout for large repositories
   ./claude-auto-fix-advanced.py --timeout 1200 https://github.com/user/large-repo.git
   ```

4. **Permission Denied**
   ```bash
   # Ensure you have push permissions to the repository
   gh repo view user/repo --json permissions
   ```

### Debug Mode
Enable verbose logging:
```bash
export CLAUDE_DEBUG=1
./claude-auto-fix-advanced.py https://github.com/user/repo.git
```

## Contributing

To add new issue detection patterns:

1. Update `issue_patterns` in the script
2. Add corresponding fix prompts
3. Test with sample repositories
4. Document the new pattern type

## License

MIT License - Feel free to modify and distribute.

## Support

For issues and questions:
- Check the log files in `/tmp/claude-auto-fix.log`
- Review GitHub CLI and Claude Code documentation
- Open an issue in the repository