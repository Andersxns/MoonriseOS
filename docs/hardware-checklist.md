# Real hardware checklist (stage 9)

For the owner to run on each real machine. VMs cannot prove graphics, Wi-Fi,
sleep, brightness, webcams or anti-cheat, so none of these are marked passed
until a real machine has done them. First machine: the Acer Aspire A315-35.

Before you start: keep Windows (if any) and its BitLocker recovery key; use a
spare disk or a machine you can wipe. Write the ISO to a USB stick yourself
(Moonrise's tools never write to USB sticks).

Record for each machine: model, CPU, GPU, Wi-Fi chip (`lspci -nn`, `lsusb`),
ISO file name and its `.commit`. After each section, run `moonrise report` and
keep the file (it hides your name, serial numbers and network names).

## Live USB

1. [ ] Boots from USB in UEFI mode (Secure Boot off). Note the firmware key for the boot menu.
2. [ ] Boot menu appears; the default entry starts the desktop.
3. [ ] Screen at native resolution; moving windows is smooth.
4. [ ] Wi-Fi: connect to your network; open a web page in Firefox.
5. [ ] Sound: play a video with sound through speakers.

## Install

6. [ ] Installer: erase disk, Btrfs (default). Note how long it took.
7. [ ] If the machine has Windows: "Install alongside". Check the summary names the right disk and partitions before pressing Install. Afterwards Windows still starts from the firmware boot menu, and BitLocker did not ask for the recovery key (if it did, write that down).
8. [ ] First boot: boot menu shows "Standard kernel" first; login screen shows the Moonrise logo; Welcome opens after login.

## Installed system

9. [ ] Wi-Fi reconnects after a restart.
10. [ ] Bluetooth: pair headphones or a mouse.
11. [ ] Audio: speakers, headphone jack (plug in and out), microphone (Settings → Sound → input level moves).
12. [ ] Graphics acceleration: `moonrise check graphics` says hardware rendering; a YouTube video in Firefox plays smoothly at 1080p.
13. [ ] Brightness keys change the screen brightness; volume keys work.
14. [ ] Suspend and resume three times (close the lid, open it): Wi-Fi and sound work after each.
15. [ ] External monitor (HDMI or USB-C): shows a picture; can be arranged in Settings → Displays.
16. [ ] Touchpad: two-finger scroll, tap to click (if switched on), three-finger gestures.
17. [ ] Webcam: Camera app or a video call shows a picture.
18. [ ] Printing: a network printer is found by Settings → Printers and prints a test page.
19. [ ] Battery: Settings → Power shows a percentage; power profiles switch.

## Updates and recovery

20. [ ] Updater: news shown (if any), update runs, boot check passes, restart works.
21. [ ] Rollback: in the boot menu, Snapshots → pick the snapshot from before the update → boot it → `moonrise undo` → restart: the system is as before the update.
22. [ ] App Library: install one Arch app, one Flathub app and one CachyOS app; each starts; remove them again.

## Gaming (only if you want to test it)

23. [ ] Welcome → Gaming → Steam: Steam installs, starts and reaches its login screen; a free game starts.
24. [ ] Anti-cheat setup: **only if you agree to Secure Boot key changes on this machine.** Follow the anti-cheat screen; afterwards "Restart into Anti-Cheat Mode" and "Check Status". Write down every `[FAIL]` line. Do not report "Fortnite works" unless the game itself started and played.

## Report

For each failed item: what you did, what happened, and the `moonrise report` file.
