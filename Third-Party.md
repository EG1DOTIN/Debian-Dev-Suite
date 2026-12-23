# Third-Party Licenses, Attributions & Trademark Notices

**Debian Dev Suite** is an **orchestration, automation, configuration, and integration framework** authored under the [MIT License](LICENSE). **We do not claim authorship, ownership, or sponsorship of any third-party software, libraries, container images, fonts, or trademarks installed, invoked, or referenced by this suite.**

All third-party components remain the intellectual property and copyright of their respective authors, contributors, and organizations, and are governed solely by their own upstream licenses.

---

## 1. Summary of Ownership & Licensing

- **Original repository content** (installer scripts, `Setup-Doctor` diagnostics, configuration templates, PySide6 manager/utility wrappers, documentation): licensed under the **[MIT License](LICENSE)**.
- **Third-party software, runtimes, libraries, container images, and fonts**: installed from official OS repositories (`apt`), official upstream releases, or container registries. They are **not** relicensed under this repository's MIT License.
- **User responsibility**: When installing, distributing, or modifying any third-party component through this suite, you are responsible for complying with that component's own license terms (for example, GPL/LGPL copyleft obligations, MongoDB SSPL, or Oracle PUEL if you explicitly opt into `--with-extpack` for VirtualBox).

---

## 2. Third-Party Components Inventory

### 2.1 AI, Local LLMs & Self-Hosted Services

| Component | Upstream Author / Organization | Official Project | License (SPDX / Upstream) | Role / Module |
| :--- | :--- | :--- | :--- | :--- |
| **llama.cpp** | Georgi Gerganov & Contributors | [github.com/ggerganov/llama.cpp](https://github.com/ggerganov/llama.cpp) | `MIT` | Local GGUF LLM inference engine (`Setup-LLAMA-CPP`, `Setup-LLAMA-CPP-LEGACY`) |
| **LibreChat** | Danny Avila & LibreChat Contributors | [github.com/LibreChat-AI/LibreChat](https://github.com/LibreChat-AI/LibreChat) | `MIT` | Self-hosted AI chat web UI (`Setup-Libre-Chat`) |
| **MongoDB** | MongoDB, Inc. | [mongodb.com](https://www.mongodb.com) | `SSPL-1.0` | Local document database for LibreChat (`Setup-Libre-Chat`) |
| **Meilisearch** | Meilisearch Inc. & Contributors | [github.com/meilisearch/meilisearch](https://github.com/meilisearch/meilisearch) | `MIT` (Engine) | Optional local full-text search profile for LibreChat (`Setup-Libre-Chat`) |
| **Forgejo** | Codeberg e.V. & Forgejo Contributors | [forgejo.org](https://forgejo.org) | `GPL-3.0-or-later` | Self-hosted Git forge isolated on `127.0.0.1` (`Setup-Local-GitHub`) |
| **SQLite** | D. Richard Hipp & Contributors | [sqlite.org](https://sqlite.org) | Public Domain (`blessing`) | Embedded WAL database used by Forgejo (`Setup-Local-GitHub`) |

### 2.2 Developer CLI, Editors, Runtimes & Containers

| Component | Upstream Author / Organization | Official Project | License (SPDX / Upstream) | Role / Module |
| :--- | :--- | :--- | :--- | :--- |
| **ripgrep (`rg`)** | Andrew Gallant (`BurntSushi`) | [github.com/BurntSushi/ripgrep](https://github.com/BurntSushi/ripgrep) | `MIT` / `Unlicense` | Fast recursive regex search (`Setup-Dev-Tools`) |
| **fd** | David Peter (`sharkdp`) | [github.com/sharkdp/fd](https://github.com/sharkdp/fd) | `MIT` / `Apache-2.0` | Fast `.gitignore`-aware `find` alternative (`Setup-Dev-Tools`) |
| **fzf** | Junegunn Choi (`junegunn`) | [github.com/junegunn/fzf](https://github.com/junegunn/fzf) | `MIT` | Interactive command-line fuzzy finder (`Setup-Dev-Tools`) |
| **bat** | David Peter (`sharkdp`) | [github.com/sharkdp/bat](https://github.com/sharkdp/bat) | `MIT` / `Apache-2.0` | Syntax-highlighting `cat` alternative (`Setup-Dev-Tools`) |
| **eza** | eza-community (origin: `exa` by Benjamin Sago) | [github.com/eza-community/eza](https://github.com/eza-community/eza) | `EUPL-1.2` | Modern colorized `ls` replacement (`Setup-Dev-Tools`) |
| **zoxide** | Ajeet D'Souza (`ajeetdsouza`) | [github.com/ajeetdsouza/zoxide](https://github.com/ajeetdsouza/zoxide) | `MIT` | Smart directory navigation (`Setup-Dev-Tools`) |
| **xh** | `ducaale` & Contributors | [github.com/ducaale/xh](https://github.com/ducaale/xh) | `MIT` | Terminal HTTP/REST client (`Setup-Dev-Tools`) |
| **git-delta** | Dan Davison (`dandavison`) | [github.com/dandavison/delta](https://github.com/dandavison/delta) | `MIT` | Syntax-highlighting pager for Git diffs (`Setup-Dev-Tools`) |
| **lazygit** | Jesse Duffield (`jesseduffield`) | [github.com/jesseduffield/lazygit](https://github.com/jesseduffield/lazygit) | `MIT` | Terminal UI for Git (`Setup-Dev-Tools`) |
| **lazydocker** | Jesse Duffield (`jesseduffield`) | [github.com/jesseduffield/lazydocker](https://github.com/jesseduffield/lazydocker) | `MIT` | Terminal UI for Docker/Podman (`Setup-Dev-Tools`) |
| **uv** | Astral Software Inc. | [github.com/astral-sh/uv](https://github.com/astral-sh/uv) | `MIT` / `Apache-2.0` | Fast Python package & venv manager (`Setup-Dev-Tools`) |
| **fnm** | Gal Schlezinger (`Schniz`) | [github.com/Schniz/fnm](https://github.com/Schniz/fnm) | `GPL-3.0-only` | Fast Node.js version manager (`Setup-Dev-Tools`) |
| **Docker Engine / Moby** | Docker Inc. & Moby Contributors | [github.com/moby/moby](https://github.com/moby/moby) | `Apache-2.0` | Container runtime (`Setup-Dev-Tools`, `Setup-Libre-Chat`, `Setup-Local-GitHub`) |
| **Podman** | Red Hat & Containers Community | [github.com/containers/podman](https://github.com/containers/podman) | `Apache-2.0` | Optional rootless daemonless container engine (`Setup-Dev-Tools`) |
| **tmux** | Nicholas Marriott & Contributors | [github.com/tmux/tmux](https://github.com/tmux/tmux) | `ISC` | Terminal multiplexer (`Setup-Tmux`) |
| **Geany & Geany-Plugins** | Enrico Tröger, Nick Treleaven, Matthew Brush & Geany Team | [geany.org](https://www.geany.org) | `GPL-2.0-or-later` | Lightweight GTK IDE & plugins (`Setup-Geany`) |
| **Geany Themes** | Geany Themes Project & Contributors | [github.com/geany/geany-themes](https://github.com/geany/geany-themes) | Various Open Source | Curated editor color schemes (`Setup-Geany`) |
| **Pandoc** | John MacFarlane & Contributors | [github.com/jgm/pandoc](https://github.com/jgm/pandoc) | `GPL-2.0-or-later` | Local Markdown-to-HTML converter (`Setup-MD-Viewer`) |
| **surf** | suckless.org Community | [surf.suckless.org](https://surf.suckless.org) | `MIT` | Minimal WebKitGTK preview browser (`Setup-MD-Viewer`) |
| **GitHub Markdown CSS** | Sindre Sorhus | [github.com/sindresorhus/github-markdown-css](https://github.com/sindresorhus/github-markdown-css) | `MIT` | Markdown typography stylesheet inspiration (`Setup-MD-Viewer`) |
| **Highlight.js** | Egor Khmelev & Contributors | [highlightjs.org](https://highlightjs.org) | `BSD-3-Clause` | Syntax highlighting reference (`Setup-MD-Viewer`) |

### 2.3 Desktop Utilities, Graphics, Typing & Productivity

| Component | Upstream Author / Organization | Official Project | License (SPDX / Upstream) | Role / Module |
| :--- | :--- | :--- | :--- | :--- |
| **PySide6 (Qt for Python)** | The Qt Company | [qt.io/qt-for-python](https://www.qt.io/qt-for-python) | `LGPL-3.0-only` | GUI toolkit for Manager, Brightness, and Battery Monitor |
| **brightnessctl** | Daniel Khodabakhsh (`Hummer12007`) | [github.com/Hummer12007/brightnessctl](https://github.com/Hummer12007/brightnessctl) | `MIT` | Hardware sysfs backlight control (`Setup-Brightness`) |
| **xrandr** | Keith Packard & X.Org Foundation | [gitlab.freedesktop.org/xorg/app/xrandr](https://gitlab.freedesktop.org/xorg/app/xrandr) | `MIT` / X11 | Software brightness & gamma control (`Setup-Brightness`) |
| **IBus** | Peng Huang & IBus Contributors | [github.com/ibus/ibus](https://github.com/ibus/ibus) | `LGPL-2.1-or-later` | Input method framework (`Setup-Hinglish`) |
| **m17n-lib & m17n-db** | AIST & GNU Project | [nongnu.org/m17n](https://www.nongnu.org/m17n/) | `LGPL-2.1-or-later` | Phonetic Hindi transliteration engine & tables (`Setup-Hinglish`) |
| **Lohit Devanagari** | Red Hat & Fedora Project | [pagure.io/lohit](https://pagure.io/lohit) | `OFL-1.1` | Devanagari Unicode font (`Setup-Hinglish`) |
| **Noto Color Emoji** | Google LLC | [github.com/googlefonts/noto-emoji](https://github.com/googlefonts/noto-emoji) | `OFL-1.1` | Emoji font (`Setup-Hinglish`) |
| **Conky** | Brenden Matthews, Philip Kovacs & Contributors | [github.com/brndnmtthws/conky](https://github.com/brndnmtthws/conky) | `GPL-3.0-or-later` | Desktop system monitor (`Setup-Detailed-Conkey`) |
| **Lua** | PUC-Rio | [lua.org](https://www.lua.org) | `MIT` | Scripting language used by Conky & GeanyLua |
| **Flameshot** | Alejandro Sirgo & Flameshot Contributors | [github.com/flameshot-org/flameshot](https://github.com/flameshot-org/flameshot) | `GPL-3.0-or-later` | Annotated screenshot utility (`Setup-Capture`) |
| **SimpleScreenRecorder** | Maarten Baert (`MaartenBaert`) | [github.com/MaartenBaert/ssr](https://github.com/MaartenBaert/ssr) | `GPL-3.0-or-later` | Low-overhead X11 screen & audio recorder (`Setup-Capture`) |
| **KolourPaint** | KDE Community | [github.com/KDE/kolourpaint](https://github.com/KDE/kolourpaint) | `GPL-2.0-or-later` / `LGPL-2.0-or-later` | Lightweight raster pixel & mockup editor (`Setup-Drawing`) |
| **Xournal++** | Xournal++ Developers | [github.com/xournalpp/xournalpp](https://github.com/xournalpp/xournalpp) | `GPL-2.0-or-later` | Whiteboard sketching & PDF annotation (`Setup-Drawing`) |
| **Joplin** | Laurent Cozic & Contributors | [github.com/laurent22/joplin](https://github.com/laurent22/joplin) | `MIT` | Local-first Markdown notes & E2EE sync (`Setup-Notes`) |
| **KeePassXC** | KeePassXC Team (`keepassxreboot`) | [github.com/keepassxreboot/keepassxc](https://github.com/keepassxreboot/keepassxc) | `GPL-2.0-only` / `GPL-3.0-only` | Offline encrypted password manager & SSH agent (`Setup-Secrets`) |
| **rclone** | Nick Craig-Wood (`ncw`) & Contributors | [rclone.org](https://rclone.org) | `MIT` | Cloud storage sync & FUSE mount (`Setup-GDrive`, `Setup-Config-Sync`) |
| **FUSE 3 (`libfuse`)** | Miklos Szeredi & Contributors | [github.com/libfuse/libfuse](https://github.com/libfuse/libfuse) | `LGPL-2.1-only` / `GPL-2.0-only` | Userspace filesystem layer (`Setup-GDrive`) |

### 2.4 System, Power, Security, Virtualization & Diagnostics

| Component | Upstream Author / Organization | Official Project | License (SPDX / Upstream) | Role / Module |
| :--- | :--- | :--- | :--- | :--- |
| **Oracle VirtualBox** | Oracle Corporation | [virtualbox.org](https://www.virtualbox.org) | `GPL-2.0-only` (Base) / `PUEL` (Optional ExtPack) | Desktop virtualization hypervisor (`Setup-Virtual-Box`) |
| **DKMS** | Dell & Linux Community | [github.com/dell/dkms](https://github.com/dell/dkms) | `GPL-2.0-or-later` | Dynamic kernel module rebuilds (`Setup-Virtual-Box`) |
| **TLP** | Thomas Koch (`linrunner`) & Contributors | [linrunner.de/tlp](https://linrunner.de/tlp/) | `GPL-2.0-or-later` | Power & battery management (`Setup-Deep-Sleep`, `Setup-Battery-Monitor`) |
| **earlyoom** | Jakob Unterwurzacher (`rfjakob`) | [github.com/rfjakob/earlyoom](https://github.com/rfjakob/earlyoom) | `MIT` | Userspace OOM freeze prevention (`Setup-LowRAM-Boost`) |
| **zram-tools** | Linux Kernel & Debian Maintainers | [kernel.org](https://www.kernel.org) | `GPL-2.0-only` | Compressed in-RAM swap configuration (`Setup-LowRAM-Boost`) |
| **UFW / GUFW** | Canonical, Jamie Strandboge & Marcos Costales | [github.com/costales/gufw](https://github.com/costales/gufw) | `GPL-3.0-or-later` | Host firewall CLI & desktop frontend (`Setup-Firewall-Sandbox`) |
| **Firejail** | `netblue30` & Contributors | [github.com/netblue30/firejail](https://github.com/netblue30/firejail) | `GPL-2.0-only` | Namespace & seccomp-bpf sandbox (`Setup-Firewall-Sandbox`) |
| **systemd-timesyncd** | systemd Development Team | [systemd.io](https://systemd.io) | `LGPL-2.1-or-later` | NTP time synchronization daemon (`Setup-Sync-Time`) |
| **chrony** | Richard Curnow, Miroslav Lichvar & Contributors | [chrony-project.org](https://chrony-project.org) | `GPL-2.0-or-later` | NTP synchronization daemon (`Setup-Sync-Time`) |
| **curl** | Daniel Stenberg & Contributors | [curl.se](https://curl.se) | `curl` (MIT-compatible) | HTTP/TLS transfers & date bootstrap (`Setup-Sync-Time`, installers) |
| **GNU coreutils / util-linux / tar / gzip** | Free Software Foundation & util-linux Contributors | [kernel.org/pub/linux/utils/util-linux](https://www.kernel.org/pub/linux/utils/util-linux/) | `GPL-3.0-or-later` / `GPL-2.0-or-later` | Diagnostics, archiving & system utilities (`Setup-Doctor`, `Setup-Config-Sync`) |
| **pciutils / lm-sensors** | Martin Mares, Frodo Looijaard & Contributors | [github.com/lm-sensors/lm-sensors](https://github.com/lm-sensors/lm-sensors) | `GPL-2.0-or-later` | Hardware PCI & thermal inspection (`Setup-Doctor`) |
| **PulseAudio / PipeWire / ALSA / libnotify** | freedesktop.org & ALSA Project | [freedesktop.org](https://www.freedesktop.org) | `LGPL-2.1-or-later` / `MIT` / `GPL` | Audio playback & desktop notifications (`Setup-Battery-Monitor`) |
| **Vulkan SDK / CUDA Toolkit** *(optional)* | Khronos Group / NVIDIA Corporation | [vulkan.org](https://www.vulkan.org) | `Apache-2.0` / NVIDIA EULA | Optional GPU acceleration backends (`Setup-LLAMA-CPP`) |

---

## 3. Trademark & Brand Acknowledgment

All product names, project names, logos, service marks, and trademarks referenced in this repository are the property of their respective owners. Mentioning or integrating them does **not** imply endorsement, partnership, sponsorship, or affiliation by any third-party organization, including but not limited to:

- **Debian** is a registered trademark of Software in the Public Interest, Inc.
- **Linux®** is the registered trademark of Linus Torvalds in the U.S. and other countries.
- **Qt** and **PySide** are trademarks of The Qt Company Ltd.
- **Oracle** and **VirtualBox** are trademarks or registered trademarks of Oracle and/or its affiliates.
- **GitHub** is a trademark of GitHub, Inc.
- **Docker** and the Moby logo are trademarks or registered trademarks of Docker, Inc.
- **MongoDB** is a trademark of MongoDB, Inc.
- **Google**, **Google Drive**, and **Noto** are trademarks of Google LLC.
- **NVIDIA** and **CUDA** are trademarks of NVIDIA Corporation.
- **Vulkan** is a trademark of The Khronos Group Inc.
- **Forgejo**, **LibreChat**, **Meilisearch**, **Joplin**, **KeePassXC**, **Flameshot**, **SimpleScreenRecorder**, **KolourPaint**, **Xournal++**, **Geany**, **Conky**, **MX Linux**, **antiX**, and all other tool names remain trademarks of their respective maintainers and projects.

---

## 4. Security & Warranty Disclaimer

Debian Dev Suite applies hardened configuration defaults (strict `127.0.0.1` loopback binding, telemetry opt-outs, checksum verification where published, and least-privilege permissions). However, **Debian Dev Suite provides no guarantee or warranty regarding third-party software**, including security vulnerabilities, bugs, or upstream license changes. Keep your system and installed packages updated through your distribution and upstream channels.

---

## 5. Attribution Corrections

If any copyright holder, upstream maintainer, or contributor notices an inaccurate license, URL, author attribution, or trademark reference in this file, please open an issue or pull request so it can be corrected promptly.
