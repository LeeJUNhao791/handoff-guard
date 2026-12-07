# Security scope

handoff-guard identifies a narrow set of lexical host execution handoff patterns. It does not contain malicious processes, prove a repository safe, remediate vulnerabilities, or detect every secret. Blocking output reflects this package's fixed review policy, not a finding that the author or code is malicious.

The scanner reads local data and invokes only a trusted Git installation for bounded plumbing. It does not run project builds, scripts, hooks, filters, text converters, agent tools, or installers. No network is required by scanning. Global Git configuration and inherited GIT_* overrides are disabled. Supported agent configuration is project-local and explicitly enumerated in the READMEs.

Trust assumptions: the Python/Git binaries, operating system, filesystem, and scanner installation are trusted. The repository is stable while being read. Concurrent hostile modifications, compromised Git/Python, filesystem races, and OS-level containment are outside scope. Git metadata/path/encoding limits may reject a legitimate repository; exit 2 must never be interpreted as safe.

Reports omit source excerpts and sensitive values. Pattern-shaped tokens embedded in paths are redacted; arbitrary secrets placed in filenames cannot be guaranteed detectable. Review generated reports before sharing them. Test fixtures contain invented patterns only.

No public security contact or remote repository has been established for this local preview. For a later shared deployment, use its maintainer-designated private security channel. Describe the minimal synthetic reproduction and expected/actual exit status; do not disclose live credentials or run untrusted payloads to demonstrate a scanner defect.
