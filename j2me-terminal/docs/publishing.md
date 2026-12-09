# Publishing J2ME Terminal

The release is the launcher, its Java ME compatibility runtime, and their documentation. PES 2010 is a local compatibility test. Keep the game JAR, firmware, original game assets, and game screenshots out of public downloads and store listings. Use a small original MIDlet for public demos and automated compatibility checks.

## Publish a direct GitHub download

The [0.3.1 pre-release](https://github.com/nivandosoares/asobou/releases/tag/j2me-v0.3.1) is published and downloadable. A direct GitHub download does not add the package to Debian or Ubuntu's package archives, or configure an APT update channel.

1. Build with `make deb` and run the renderer suite, the packaged smoke test, and Lintian.
2. Verify that the source and binary assets contain no game JARs, firmware, or game screenshots. Generate `SHA256SUMS` for the files users will download.
3. On the fork's **Releases** page, choose **Draft a new release**. Use a `j2me-v<version>` tag pointing to the tested commit on `j2me`; that tag namespace is separate from upstream Asobou's `v<version>` tags.
4. Attach the `.deb`, `.dsc`, source `.tar.xz`, and `SHA256SUMS`. List the checks actually performed and mark builds with known validation gaps as pre-releases.
5. After publishing, open the public release and download the assets to a clean directory. Verify them with `sha256sum -c SHA256SUMS`.

## Release ownership

- Nivando Soares (`sidvandoni@gmail.com`) maintains J2ME Terminal and its Debian package. Use the project identity for package metadata; keep credit for Asobou upstream separate.
- The launcher and runtime source are licensed under MIT. Keep the license text, copyright holder information, and Debian copyright metadata with all distributions. The maintainer address in Debian metadata is the public support contact.
- Publish a source repository with an issue tracker, a tagged release, and release notes. Put the repository URL in Debian metadata and the store listing. Publish SHA-256 checksums for direct downloads and document which version each checksum covers.
- Test the package in a clean Debian and Ubuntu environment. Check install, launch, quit, upgrade with saved data, and removal. Run Lintian on the source and binary uploads. Record Java versions and terminal modes actually tested. Before a stable release, exercise PES through a match and verify audio on a real device.

## Pick a distribution channel

| Channel | What it delivers | What is needed |
| --- | --- | --- |
| Release download | A versioned Debian package users can install with local APT | Public release metadata, licensing, package checks, and checksums |
| Project APT repository | APT install and upgrades from your repository | HTTPS hosting, signed repository metadata, and an archive public key users configure with `Signed-By` |
| Official Debian archive | Discovery and maintenance through Debian | Check existing packages and WNPP requests, file an Intent To Package, prepare the source upload, run Lintian, and request a Debian Developer sponsor if you lack upload rights |
| Snap Store | A store listing and updates via snapd | Ubuntu One publisher account, globally unique snap name, a tested snap build, listing metadata, and store review |

[Debian sponsor workflow](https://www.debian.org/doc/manuals/developers-reference/developers-reference.en.html#sponsoring-packages) · [Debian Mentors process](https://wiki.debian.org/DebianMentorsFaq) · [APT repository authentication](https://manpages.debian.org/stable/apt/apt-secure.8.en.html) · [Snap Store publishing](https://snapcraft.io/docs/releasing-your-app/)

## Snap review and confinement

Start with strict confinement. A snap build needs to stage its own Python and headless OpenJDK for the target base and architecture. Test that the launcher sees user-selected JARs through the `home` interface, writes saves to `SNAP_USER_COMMON`, and works after a refresh. The Debian default of looking in the user's Downloads directory needs adaptation because strict snaps receive a snap-specific home. Test MIDI separately before deciding which audio interfaces the app requires. Verify the working directory, keyboard, mouse, and renderer behavior inside confinement. Use an original demo and summary for the listing. Release a tested build to edge before promoting it to stable.

The Debian build runs each imported JAR as code under the user's account. An isolated JVM process gives the launcher a separate process from the game. It does not enforce a security boundary. The public documentation and store listing should tell users to load trusted JARs and explain which files a confined snap can access.

[Snap confinement](https://snapcraft.io/docs/explanation/security/snap-confinement/) · [Home interface](https://snapcraft.io/docs/reference/interfaces/home-interface/) · [Snap data locations](https://snapcraft.io/docs/reference/administration/data-locations/) · [Snap name registration](https://snapcraft.io/docs/registering-your-app-name/)
