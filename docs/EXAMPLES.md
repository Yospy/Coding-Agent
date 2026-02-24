# Fusion Usage Examples

This document provides practical examples of using Fusion for common development tasks.

## Table of Contents

1. [Exploring a New Codebase](#exploring-a-new-codebase)
2. [Writing and Modifying Code](#writing-and-modifying-code)
3. [Running Commands and Tests](#running-commands-and-tests)
4. [Debugging Issues](#debugging-issues)
5. [Resuming Work Sessions](#resuming-work-sessions)

---

## Exploring a New Codebase

### Finding Files

```
[abc12345]> Find all Python files in this project
```

Fusion uses the `glob` tool to locate files:
- Supports patterns like `*.py`, `src/**/*.js`
- Returns matching files sorted by modification time

### Reading File Contents

```
[abc12345]> Read the main.py file and explain what it does
```

Fusion reads the file and provides analysis:
- Explains code structure and logic
- Identifies key functions and classes
- Suggests improvements if asked

### Understanding Project Structure

```
[abc12345]> What's the structure of this project? List all directories.
```

Fusion combines multiple tools:
1. Uses `glob` to find all files
2. Analyzes directory patterns
3. Explains the architecture

---

## Writing and Modifying Code

### Creating New Files

```
[abc12345]> Create a new utility function in utils/helpers.py that \
formats dates in ISO 8601 format
```

Fusion:
- Creates parent directories automatically
- Writes well-documented code
- Follows existing code style

### Modifying Existing Code

```
[abc12345]> Add error handling to the database connection in db.py
```

Fusion:
- Reads the existing file first
- Understands the context
- Makes targeted modifications
- Preserves existing functionality

### Refactoring

```
[abc12345]> Refactor the User class to use properties instead of getters
```

Fusion:
- Identifies all affected code
- Makes consistent changes
- Verifies the refactoring is complete

---

## Running Commands and Tests

### Running Shell Commands

```
[abc12345]> Run the test suite with pytest
```

All commands run in isolated Docker containers for safety.

### Installing Dependencies

```
[abc12345]> Install the requests library and add it to requirements.txt
```

Fusion can:
- Run pip install in the sandbox
- Update dependency files
- Verify installation succeeded

### Building Projects

```
[abc12345]> Build the project and show me any errors
```

Fusion executes build commands and analyzes output:
- Identifies error messages
- Suggests fixes for common issues
- Can iterate on fixes until build succeeds

---

## Debugging Issues

### Analyzing Error Messages

```
[abc12345]> I'm getting this error: ImportError: No module named 'config'
Help me fix it.
```

Fusion:
- Reads relevant files
- Identifies the issue
- Suggests and implements fixes

### Finding Code Issues

```
[abc12345]> Find any potential bugs in the payment processing code
```

Fusion reviews code for:
- Logic errors
- Edge cases
- Security vulnerabilities
- Performance issues

### Tracing Execution Flow

```
[abc12345]> Trace how a request flows from the API endpoint to the database
```

Fusion:
- Maps the code flow
- Identifies all components involved
- Explains the data transformations

---

## Resuming Work Sessions

### Starting a New Session

```bash
# Start fresh in current directory
fusion

# Start in a specific project
fusion --workdir /path/to/project
```

### Resuming a Previous Session

```bash
# List available sessions
fusion --workdir /path/to/project

# Resume by session ID
fusion --session abc12345
```

When resumed, Fusion:
- Loads the session summary
- Restores recent conversation context
- Continues where you left off

### Session Commands

```
[abc12345]> /session    # Show session info
[abc12345]> /clear      # Clear conversation history
[abc12345]> /help       # Show available commands
[abc12345]> /exit       # Exit Fusion
```

---

## Advanced Examples

### Multi-Step Tasks

You can chain multiple requests:

```
[abc12345]> Read the API endpoints in routes.py, then create \
corresponding integration tests in tests/test_routes.py
```

Fusion maintains context across the conversation.

### Multi-line Input

For complex requests, use backslash continuation:

```
[abc12345]> I need you to: \
1. Find all uses of deprecated_function() \
2. Replace them with new_function() \
3. Update the imports \
4. Run the tests to verify
```

### Debugging Mode

For troubleshooting Fusion itself:

```bash
fusion --debug --log-file fusion.log
```

This shows detailed operation logs (API keys are automatically masked).

---

## Tips for Best Results

1. **Be Specific**: "Add validation to email field" is better than "fix the form"

2. **Provide Context**: Mention relevant files or previous conversation points

3. **Iterate**: If the first result isn't perfect, give feedback and refine

4. **Use Sessions**: Resume sessions to maintain context across work periods

5. **Check Results**: Review generated code before deploying to production

---

## Common Patterns

### Code Review Request
```
[abc12345]> Review the changes in user_auth.py and suggest improvements
```

### Documentation Generation
```
[abc12345]> Generate docstrings for all public functions in api.py
```

### Test Writing
```
[abc12345]> Write unit tests for the validate_email function
```

### Bug Hunting
```
[abc12345]> Why might the login function return None for valid credentials?
```

### Performance Analysis
```
[abc12345]> This query is slow. Analyze db_queries.py and suggest optimizations
```
