---
name: python-figures
description: "Defaults for scientific figures in Python: Seaborn on top of Matplotlib, publication-quality styling, output formats, and the pre-approval to install Seaborn into an isolated environment. Use before writing any Python plotting code or making a figure."
---

# Python figures

Part of the shared Pawsey agent guidance (`agents/AGENTS.md` in linsalrob/pawsey); loaded on demand to keep startup context small.

## Python figures and visualisation

When creating scientific figures or exploratory visualisations in Python, use
**Seaborn as the default plotting library**, with Matplotlib underneath where
needed for lower-level control.

- Prefer Seaborn for statistical plots, distributions, categorical plots,
  regression plots, heatmaps, and general publication-quality scientific
  visualisation.
- Use Matplotlib directly when Seaborn does not provide the required plot type
  or when precise low-level figure control is necessary.
- Prefer clear, publication-quality figures with:
  - readable axis labels and units;
  - appropriate legends;
  - sensible figure dimensions;
  - consistent typography;
  - colour palettes that remain interpretable and, where practical,
    colour-blind accessible;
  - minimal unnecessary visual clutter.
- Do not use arbitrary or decorative styling when a simpler scientific
  presentation communicates the result more clearly.
- Save figures at appropriate resolution and in formats suitable for the
  requested use. Prefer vector formats such as PDF or SVG for line art and
  plots when practical, and high-resolution PNG for raster output.

If Seaborn is not installed, the agent is explicitly authorised to install it
temporarily without asking for additional permission.

Prefer installation into the currently active project, Conda, virtualenv, or
other isolated Python environment, for example:

    python -m pip install seaborn

or, when using Conda/Mamba:

    mamba install seaborn

Do not install Seaborn system-wide or modify the host operating system merely
to create a figure.

If no suitable Python environment exists, the agent may create a temporary isolated
environment, install Seaborn and its required plotting dependencies there, and
use that environment for the analysis. Temporary environments need not be
committed to the repository.

Installing Seaborn for an in-scope analysis is considered a routine,
pre-approved dependency action and does not require separate user approval.

When writing reusable analysis scripts or notebooks, import Seaborn explicitly,
normally as:

    import seaborn as sns

and use Seaborn by default unless there is a technical or scientific reason to
choose another visualisation library.
