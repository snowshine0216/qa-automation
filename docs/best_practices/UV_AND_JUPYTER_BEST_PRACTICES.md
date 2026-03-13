# UV and Jupyter Best Practices

This document outlines best practices for Python package management using `uv` and integrating with Jupyter notebooks in a professional development environment.

## Table of Contents

- [UV Package Manager Overview](#uv-package-manager-overview)
- [Setting Up Project-Specific Jupyter Kernel](#setting-up-project-specific-jupyter-kernel)
- [Managing Dependencies with uv](#managing-dependencies-with-uv)
- [Jupyter Notebook Best Practices](#jupyter-notebook-best-practices)
- [Troubleshooting](#troubleshooting)

---

## UV Package Manager Overview

[uv](https://github.com/astral-sh/uv) is an extremely fast Python package installer and resolver, providing:

- **10-100x faster** dependency installation compared to pip
- **Reproducible builds** with lock files (`uv.lock`)
- **Built-in virtual environment** management
- **Drop-in replacement** for pip commands

### Installation

```bash
# macOS (Homebrew)
brew install uv

# Linux/macOS (official installer)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Verify installation
uv --version
```

---

## Setting Up Project-Specific Jupyter Kernel

To ensure your notebooks use the project's specific Python environment and dependencies, you can register it as a custom Jupyter kernel.

### Prerequisites

Make sure `ipykernel` is installed in your project:

```bash
# Add ipykernel to your project
uv add ipykernel

# Or install directly
uv pip install ipykernel
```

### Step 1: Activate Virtual Environment

First, ensure your project's virtual environment is activated:

```bash
source .venv/bin/activate
```

### Step 2: Register the Kernel

Run the following command to register the current environment as a new Jupyter kernel:

```bash
python -m ipykernel install --user --name=<project-name> --display-name="<Display Name>"
```

**Example:**
```bash
python -m ipykernel install --user --name=quality-management --display-name="Quality Management (Python 3.13)"
```

### Step 3: Verify Registration

Run the following command to view the list of available kernels:

```bash
jupyter kernelspec list
```

You should see output similar to:

```
Available kernels:
  quality-management    /Users/your_username/Library/Jupyter/kernels/quality-management
  python3               /usr/local/share/jupyter/kernels/python3
```

If you see your kernel name in the list, the registration was successful.

### Step 4: Use the Kernel in Jupyter

1. Open Jupyter Notebook or JupyterLab
2. Create a new notebook or open an existing one
3. Select your custom kernel from the **Kernel** menu → **Change Kernel**

---

## Managing Dependencies with uv

### Project Setup

```bash
# Create virtual environment with specific Python version
uv venv --python 3.13

# Activate the environment
source .venv/bin/activate

# Sync all dependencies from uv.lock
uv sync

# Include dev dependencies (pytest, etc.)
uv sync --extra dev
```

### Adding/Removing Dependencies

```bash
# Add a new dependency
uv add pandas

# Add a dev-only dependency
uv add --dev pytest

# Remove a dependency
uv remove pandas

# Update a specific package
uv lock --upgrade-package pandas
uv sync
```

### Lock File Management

```bash
# Generate/update lock file
uv lock

# Install exact versions from lock file
uv sync --locked

# Upgrade all packages
uv lock --upgrade
uv sync
```

---

## Jupyter Notebook Best Practices

### 1. Always Use Project-Specific Kernels

Avoid using the system Python kernel. Always create and use a project-specific kernel to ensure reproducibility.

### 2. Keep Notebooks Clean

- Clear outputs before committing to version control
- Use `nbstripout` to automatically strip outputs:
  ```bash
  uv add --dev nbstripout
  nbstripout --install
  ```

### 3. Organize Notebooks

```
project/
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_feature_engineering.ipynb
│   └── 03_model_training.ipynb
├── pyproject.toml
└── uv.lock
```

### 4. Use Magic Commands Wisely

```python
# Auto-reload modules when they change
%load_ext autoreload
%autoreload 2

# Display matplotlib plots inline
%matplotlib inline
```

### 5. Document Your Notebooks

- Include a markdown cell at the top with:
  - Title and description
  - Author and date
  - Required kernel name
  - Any prerequisites

---

## Troubleshooting

### Kernel Not Found

If your kernel is not appearing in Jupyter:

```bash
# Re-register the kernel
source .venv/bin/activate
python -m ipykernel install --user --name=<project-name> --display-name="<Display Name>"

# Restart Jupyter
```

### Remove a Kernel

To remove a registered kernel:

```bash
jupyter kernelspec uninstall <kernel-name>
```

**Example:**
```bash
jupyter kernelspec uninstall quality-management
```

### Kernel Crashes

If the kernel crashes frequently:

1. Check if all dependencies are installed correctly
2. Verify Python version compatibility
3. Try recreating the virtual environment:
   ```bash
   rm -rf .venv
   uv venv --python 3.13
   source .venv/bin/activate
   uv sync
   python -m ipykernel install --user --name=<project-name>
   ```

### Import Errors in Notebook

If you get `ModuleNotFoundError` in a notebook:

1. Verify you're using the correct kernel
2. Check that the package is in your `pyproject.toml`
3. Sync dependencies:
   ```bash
   source .venv/bin/activate
   uv sync
   ```

---

## Quick Reference

| Task | Command |
|------|---------|
| Create venv | `uv venv --python 3.13` |
| Activate venv | `source .venv/bin/activate` |
| Sync dependencies | `uv sync` |
| Add package | `uv add <package>` |
| Add dev package | `uv add --dev <package>` |
| Install kernel | `python -m ipykernel install --user --name=<name>` |
| List kernels | `jupyter kernelspec list` |
| Remove kernel | `jupyter kernelspec uninstall <name>` |

---

## References

- [uv Documentation](https://docs.astral.sh/uv/)
- [Jupyter Kernel Documentation](https://jupyter-client.readthedocs.io/en/latest/kernels.html)
- [ipykernel Documentation](https://ipykernel.readthedocs.io/)
