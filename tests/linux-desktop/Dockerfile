# A Linux desktop for trying the app on Linux from a Mac or a Windows PC (compose.yaml says why not from Linux).
# Webtop shows an Ubuntu desktop in a browser tab. It runs natively on Apple Silicon and on x86 PCs.
# The app does not ship from here.
# Pinned, as packaging/build.sh pins its downloads. Newer tags: https://hub.docker.com/r/linuxserver/webtop/tags
FROM lscr.io/linuxserver/webtop:ubuntu-xfce-1e5224a4-ls15

# What pywebview needs for each of its Linux window kinds, so one image can try any Linux branch:
# GTK (WebKitGTK through PyGObject), Qt (the system libraries that the pip QtWebEngine wheels load), and
# a plain browser for branches that open the page in one: Chromium, which this Webtop tag already has (the
# build stops below if a newer tag drops it). Python is Ubuntu's own (3.14 in this tag), as a Linux
# install would use; the Mac and Windows apps ship 3.12.
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      git python3 python3-venv xdotool \
      python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
      libegl1 libgl1 libnss3 libxcomposite1 libxdamage1 libxrandr2 libxkbcommon-x11-0 libxcb-cursor0 \
      libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 \
      libxkbfile1 libxshmfence1 libasound2t64 libsnappy1v5 \
      xdg-utils libglib2.0-bin \
    && rm -rf /var/lib/apt/lists/* \
    && command -v chromium

# Window borders wide enough to grab for a resize. Applies to a new desktop home folder.
# The grep stops the build if a newer tag names its theme another way; sed alone would change nothing and say nothing.
RUN grep -q 'value="Greybird-dark"' /defaults/xfce/xfwm4.xml \
    && sed -i 's|value="Greybird-dark"|value="Greybird-dark-accessibility"|' /defaults/xfce/xfwm4.xml

COPY try-linux /usr/local/bin/
# try-linux runs code only where this file is. Anywhere else it takes itself to be on the host computer and
# sends the work to the desktop.
RUN chmod 755 /usr/local/bin/try-linux && touch /etc/linux-test-desktop
