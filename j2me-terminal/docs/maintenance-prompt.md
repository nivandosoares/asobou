# Weekly Java ME maintenance

Work in the separate Java ME maintenance checkout. Project scope is `j2me-terminal/`. The upstream Asobou tree is a reference. Read the project README, publishing guide, and recent changes first.

1. Review the current local changes and run the Debian build and original MIDlet smoke test. If a prior change is incomplete, finish or diagnose it first.
2. Pick one small improvement supported by evidence. Prioritize regressions in the packaged build, MIDP compatibility, rendering or input, and persistent saves before expanding features. Use the JDK and Python standard libraries.
3. Implement the improvement, run the relevant checks, and update the documentation with the observed result. Keep user game files out of the repository and all public artifacts.
4. Leave the tested diff in this checkout for Nivando to review. Report the changed files, test results, and open issues. If no concrete improvement is justified, report the review findings without manufacturing a change.

Keep the Java ME author and maintainer credit. Preserve upstream Asobou attribution. Use local tools and the synthetic test fixture. Avoid external writes, pushes, releases, signing, account changes, privileged installation, and license decisions. If system dependencies or credentials are missing, report the exact blocker.
