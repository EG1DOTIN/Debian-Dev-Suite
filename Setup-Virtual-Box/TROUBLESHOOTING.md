# VirtualBox Troubleshooting Guide

This guide documents common issues encountered when running **Oracle VirtualBox** on Debian / MX Linux systems—especially `Kernel driver not installed (rc=-1908)`—along with step-by-step diagnostics and fixes.

---

## Quick Diagnostic Checklist

Run these read-only checks first (no `sudo` required for most output):

```bash
# 1. Running kernel vs installed headers and VirtualBox package
uname -r
dpkg -l | grep -E 'virtualbox|linux-image|linux-headers'

# 2. Check loaded kernel modules and device node
lsmod | grep -i vbox || echo "No vbox modules loaded"
ls -la /dev/vboxdrv /etc/udev/rules.d/60-vboxdrv.rules 2>&1

# 3. Check built modules for installed kernels
find /lib/modules -path '*/misc/vbox*.ko*' 2>/dev/null | sort

# 4. Check Secure Boot state and enrolled MOK keys
mokutil --sb-state 2>/dev/null || echo "mokutil unavailable or non-UEFI"
mokutil --list-enrolled 2>/dev/null | grep -E 'Issuer:|Subject:' || true

# 5. Check service state (systemd) or init script (SysVinit)
if [ -d /run/systemd/system ]; then
    systemctl status vboxdrv --no-pager -l 2>&1 || true
else
    service vboxdrv status 2>&1 || true
fi

# 6. Check module build log and suite status
cat /var/log/vbox-setup.log 2>/dev/null || true
./setup_virtualbox_secure.sh --status
```

---

## Symptom Summary for `rc=-1908`

When starting a VM fails with:

```text
Kernel driver not installed (rc=-1908)

The VirtualBox Linux kernel driver is either not loaded or not set up correctly.
Please try setting it up again by executing '/sbin/vboxconfig' as root.
```

Check the matching scenario below:

| Symptom | Likely Cause | Fix Section |
|---|---|---|
| `vbox*.ko` exist for `uname -r`, Secure Boot is `enabled`, `mokutil --test-key` says `is not enrolled` | Module signed with an unenrolled MOK key | [Issue 1: Secure Boot](#issue-1-secure-boot-blocking-vboxdrv-modules) |
| No `vbox*.ko` under `/lib/modules/$(uname -r)/misc/`, or newer kernel installed | Missing headers or pending kernel reboot | [Issue 2: Kernel Headers / Upgrades](#issue-2-missing-kernel-headers-or-pending-kernel-upgrade) |
| `vboxdrv.service` fails with `status=203/EXEC` referencing `/opt/VirtualBox/vboxdrv.sh` | Orphaned unit files from an earlier `.run` install | [Issue 3: Orphaned systemd Units](#issue-3-orphaned-systemd-units-pointing-to-optvirtualbox) |
| Module loads, but `/dev/vboxdrv` is `root:root` mode `0600` | `/sbin/vboxconfig` reset hardened udev rules | [Issue 4: Reset udev Permissions](#issue-4-sbinvboxconfig-resets-hardened-device-permissions) |
| `/var/log/vbox-setup.log` reports compilation or missing-tool errors | Missing build tools or kernel/VirtualBox mismatch | [Issue 5: Module Build Failures](#issue-5-module-build-failures) |

---

## Issue 1: Secure Boot Blocking `vboxdrv` Modules

### Cause

With UEFI **Secure Boot** enabled, the Linux kernel refuses to load out-of-tree kernel modules (`vboxdrv`, `vboxnetflt`, `vboxnetadp`) unless they are signed by a key enrolled in the system's **Machine Owner Key (MOK)** database.

On Debian systems, Oracle's `/usr/lib/virtualbox/vboxdrv.sh` (symlinked as `/sbin/vboxconfig`) signs modules using:

- Public key: `/var/lib/shim-signed/mok/MOK.der`
- Private key: `/var/lib/shim-signed/mok/MOK.priv`

Two common pitfalls occur here:

1. Debian's `update-secureboot-policy` does not support `--new-key` / `--enroll-key` options used by `vboxdrv.sh`, so `MOK.der` may never be queued for enrollment.
2. `/var/lib/shim-signed/mok/` can contain multiple unrelated keypairs (for example, `MOK.crt`/`MOK.key` alongside `MOK.der`/`MOK.priv`), while your UEFI firmware may only trust Debian's CA and `/var/lib/dkms/mok.pub`.

### How to Confirm

```bash
# Check Secure Boot status
mokutil --sb-state

# Inspect the signature on the built module
/sbin/modinfo "/lib/modules/$(uname -r)/misc/vboxdrv.ko" | grep -E 'signer|sig_key|vermagic'

# Check whether Oracle's signing key is enrolled in MOK
mokutil --test-key /var/lib/shim-signed/mok/MOK.der

# (Optional) Check whether the system DKMS key is already enrolled
mokutil --test-key /var/lib/dkms/mok.pub
```

If `MOK.der` reports `is not enrolled` and `SecureBoot enabled` is active, choose one of the options below.

### Option A — Enroll `MOK.der` (Recommended, Persistent)

This keeps `/sbin/vboxconfig` and `vboxdrv.sh` signature checks working cleanly across future rebuilds.

1. Queue the public key for enrollment:

   ```bash
   sudo mokutil --import /var/lib/shim-signed/mok/MOK.der
   ```

   Enter a temporary one-time password when prompted.

2. Reboot the system. On the blue **MokManager** screen:
   - Select **Enroll MOK** -> **Continue** -> **Yes**.
   - Enter the temporary password you just created.
   - Continue booting normally.

3. Rebuild (if you booted into a newer kernel) and load the VirtualBox modules:

   ```bash
   sudo /sbin/vboxconfig
   ```

> [!NOTE]
> If `/var/lib/shim-signed/mok/MOK.der` does not exist yet, generate the keypair first:
>
> ```bash
> sudo mkdir -m 0700 -p /var/lib/shim-signed/mok
> sudo openssl req -nodes -new -x509 -newkey rsa:2048 -outform DER \
>     -addext "extendedKeyUsage=codeSigning" \
>     -keyout /var/lib/shim-signed/mok/MOK.priv \
>     -out /var/lib/shim-signed/mok/MOK.der
> ```

### Option B — Sign with the Already-Enrolled DKMS Key (No Reboot)

If `mokutil --test-key /var/lib/dkms/mok.pub` reports `is already enrolled` and you need to start VMs immediately without rebooting, you can re-sign the already-built modules for your running kernel with the DKMS key:

```bash
KERN_VER="$(uname -r)"
SIGN_TOOL="/lib/modules/${KERN_VER}/build/scripts/sign-file"

# Fall back to kmodsign if sign-file is not present
if [ ! -x "$SIGN_TOOL" ] && command -v kmodsign >/dev/null 2>&1; then
    SIGN_TOOL="$(command -v kmodsign)"
fi

for mod in vboxdrv vboxnetflt vboxnetadp; do
    sudo "$SIGN_TOOL" sha256 \
        /var/lib/dkms/mok.key \
        /var/lib/dkms/mok.pub \
        "/lib/modules/${KERN_VER}/misc/${mod}.ko"
done

sudo modprobe vboxdrv vboxnetflt vboxnetadp
```

> [!WARNING]
> `/usr/lib/virtualbox/vboxdrv.sh`'s internal `module_signed()` check verifies signatures strictly against `/var/lib/shim-signed/mok/MOK.der`. Running `/sbin/vboxconfig` or restarting `vboxdrv.service` later will re-sign modules with `MOK.priv`. Use **Option A** for a permanent fix.

### Option C — Disable Secure Boot in Firmware

If you do not require Secure Boot, disabling it in UEFI/BIOS settings removes the module signing requirement. This lowers boot-time integrity protection and is generally less preferable than enrolling a MOK key (Option A).

---

## Issue 2: Missing Kernel Headers or Pending Kernel Upgrade

### Cause

- Headers matching the running kernel (`linux-headers-$(uname -r)`) are missing, or `/lib/modules/$(uname -r)/build` is a broken symlink.
- A newer kernel package (for example, from `apt upgrade`) is installed, but the system has not rebooted yet or modules have not been compiled for that newer kernel.

### Fix

1. Install matching headers and build tools:

   ```bash
   sudo apt-get update
   sudo apt-get install -y --no-install-recommends build-essential dkms "linux-headers-$(uname -r)"
   ```

2. Verify the `build` symlink exists and points to valid headers:

   ```bash
   ls -la "/lib/modules/$(uname -r)/build"
   ```

   If it is missing or broken while `/usr/src/linux-headers-$(uname -r)` exists:

   ```bash
   sudo ln -sfn "/usr/src/linux-headers-$(uname -r)" "/lib/modules/$(uname -r)/build"
   ```

3. Build modules for the running kernel:

   ```bash
   sudo /sbin/vboxconfig
   ```

   To pre-build for a newly installed kernel before rebooting (replace `<TARGET_KERNEL>` with the directory name under `/lib/modules/`):

   ```bash
   sudo /usr/lib/virtualbox/vboxdrv.sh setup "<TARGET_KERNEL>"
   ```

---

## Issue 3: Orphaned `systemd` Units Pointing to `/opt/VirtualBox`

### Cause

If Oracle's universal `.run` installer was previously used and later replaced by the `.deb` package (`virtualbox-7.x`), leftover `systemd` unit files may remain in `/lib/systemd/system/` pointing to `/opt/VirtualBox/*.sh`, which no longer exists.

Typical symptoms:

- `systemctl status vboxdrv` shows `ExecStart=/opt/VirtualBox/vboxdrv.sh start (code=exited, status=203/EXEC)`.
- `dpkg -S /lib/systemd/system/vboxdrv.service` returns `no path found matching pattern`.
- `vboxweb-service`, `vboxballoonctrl-service`, and `vboxautostart-service` may also remain `enabled` instead of disabled/masked.

### Fix (systemd)

```bash
# Confirm /opt/VirtualBox is gone and the unit files are unowned by dpkg
ls -la /opt/VirtualBox 2>&1 || true
dpkg -S /lib/systemd/system/vboxdrv.service 2>&1 || true

# Disable and remove the orphaned .run unit files
sudo systemctl disable vboxdrv vboxweb-service vboxballoonctrl-service vboxautostart-service 2>/dev/null || true
sudo rm -f /lib/systemd/system/vbox{drv,web-service,balloonctrl-service,autostart-service}.service
sudo systemctl daemon-reload
```

> [!TIP]
> After cleaning up orphaned units, verify that `/sbin/vboxconfig` points to `/usr/lib/virtualbox/vboxdrv.sh` (`ls -la /sbin/vboxconfig`). On **SysVinit** systems (such as MX Linux / antiX), check `/etc/init.d/vbox*` instead of `systemd` units and re-run the suite's `--harden-only` step to disable unnecessary init scripts.

---

## Issue 4: `/sbin/vboxconfig` Resets Hardened Device Permissions

### Cause

Running `/usr/lib/virtualbox/vboxdrv.sh setup` (via `/sbin/vboxconfig`) regenerates `/etc/udev/rules.d/60-vboxdrv.rules` with Oracle's defaults (typically `GROUP="root", MODE="0600"` for `vboxdrv`), overwriting the suite's least-privilege hardening (`GROUP="vboxusers", MODE="0660"`).

### Fix

Re-apply hardening without reinstalling VirtualBox:

```bash
sudo ./setup_virtualbox_secure.sh --harden-only --user "$USER"
```

If you were just added to `vboxusers`, refresh group membership in the current shell (or log out and back in):

```bash
newgrp vboxusers
```

---

## Issue 5: Module Build Failures

### Cause

Compilation fails before signing when:

- `gcc` / `make` or matching kernel headers are missing.
- The kernel was compiled with `clang` and `LLVM`/clang tooling is absent.
- The installed VirtualBox version is older than the running Linux kernel series.

### How to Diagnose

```bash
cat /var/log/vbox-setup.log
cat /var/log/vbox-install.log 2>/dev/null || true
dmesg | grep -iE 'vbox|virtualbox|module verification|lockdown' | tail -n 30
```

If the kernel is newer than your VirtualBox package supports, upgrade `virtualbox-7.x` to the latest point release from Oracle's official HTTPS downloads (`https://www.virtualbox.org/wiki/Linux_Downloads`) using `setup_virtualbox_secure.sh`.

---

## Verification After Fixing

Confirm everything is healthy and ready to launch VMs:

```bash
# Loaded kernel modules (expect vboxdrv, vboxnetflt, vboxnetadp)
lsmod | grep -i vbox

# Hardened device node permissions (expect root:vboxusers, 0660)
ls -la /dev/vboxdrv

# VirtualBox CLI and suite health check
VBoxManage --version
./setup_virtualbox_secure.sh --status
```

---

## Attribution

**Oracle VirtualBox** is developed and distributed by Oracle Corporation (GPLv3 for the base package; see [Third-Party.md](../Third-Party.md) for upstream attributions). Debian Dev Suite provides orchestration, hardening, and troubleshooting documentation only.
