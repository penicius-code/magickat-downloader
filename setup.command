#!/bin/bash
# Installs Magickat Downloader on a Mac. Running it again repairs it and gets the newest yt-dlp.
# Running it from a newer download updates the app.
# Written for the bash 3.2 that every Mac has. Everything is in functions, so bash has
# read the whole file before anything on the disk changes.

NAME="Magickat Downloader"
IDENTIFIER="com.fizi117.magickat-downloader"  # the same as in mac.py and uninstall.command
PRIVATE="${HOME:?}/Library/Application Support/MagickatDownloader"
APP="$PRIVATE/app"
VENV="$PRIVATE/venv"
# The app's launcher uses the same folders, so what is found here is found there too.
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.deno/bin:/usr/bin:/bin:/usr/sbin:/sbin"
unset PYTHONHOME PYTHONPATH __PYVENV_LAUNCHER__

failed() {
    echo
    [ $# -gt 0 ] && echo "$1"
    echo "Something went wrong. Copy the text above and send it to whoever gave you the app."
    exit 1
}

stop() {
    echo
    echo "$1"
    exit 1
}

# ---- what is on this Mac ----

find_python() {
    # yt-dlp needs Python 3.11 or newer. Only "framework" builds can show a proper Mac window.
    # Apple's own /usr/bin/python3 is too old.
    local minor python
    for minor in 13 14 15 12 11 16 17 18 19; do
        for python in "/opt/homebrew/opt/python@3.$minor/bin/python3.$minor" \
                      "/usr/local/opt/python@3.$minor/bin/python3.$minor"; do
            usable "$python" && PYTHON="$python" && return 0
        done
    done
    for minor in 13 14 15 12 11 16 17 18 19; do
        python="/Library/Frameworks/Python.framework/Versions/3.$minor/bin/python3.$minor"
        usable "$python" && PYTHON="$python" && return 0
    done
    return 1
}

usable() {
    [ -x "$1" ] && "$1" -c 'import ensurepip, sys, sysconfig, venv
sys.exit(sys.version_info < (3, 11) or not sysconfig.get_config_var("PYTHONFRAMEWORK"))' >/dev/null 2>&1
}

has() {
    command -v "$1" >/dev/null 2>&1
}

look() {
    MISSING=()
    find_python || MISSING+=("python@3.13")
    { has ffmpeg && has ffprobe; } || MISSING+=("ffmpeg")
    has deno || MISSING+=("deno")
}

install_missing() {
    local answer="" script package
    look
    [ ${#MISSING[@]} -eq 0 ] && return
    if ! has brew; then
        echo
        echo "Still needed: ${MISSING[*]}"
        echo "They come from Homebrew (https://brew.sh), a free installer that many Mac users have."
        echo "It isn't on this Mac yet. It asks for your Mac's password and takes a few minutes."
        read -r -p "Type Y and press Enter to run Homebrew's own installer: " answer
        case "$answer" in
            [Yy]|[Yy][Ee][Ss])
                script="$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
                [ -n "$script" ] || failed "Homebrew couldn't be downloaded. Check your internet."
                /bin/bash -c "$script" || failed "Homebrew couldn't be installed."
                hash -r
                has brew || failed "Homebrew couldn't be found after installing it."
                ;;
            *)
                echo "Homebrew was not installed."
                ;;
        esac
    fi
    if has brew; then
        for package in "${MISSING[@]}"; do
            brew install "$package"  # what counts is whether it is there afterwards
        done
        hash -r
        look
    fi
    for package in ${MISSING[@]+"${MISSING[@]}"}; do
        if [ "$package" != deno ]; then
            stop "The app can't work without: ${MISSING[*]}
Run setup.command again to try once more. You can also install them yourself first
(Python 3.13 is on https://www.python.org too)."
        fi
        echo "NOTE: Deno is missing, so some YouTube videos may not work. Run setup.command again to add it."
    done
}

# ---- the app's files ----

listed() {
    # The files in a manifest.json, as "sha256  name". Skips names that could lead outside the app's folder.
    /usr/bin/osascript -l JavaScript - "$1" <<'JS'
function run(argv) {
    const text = $.NSString.stringWithContentsOfFileEncodingError(argv[0], $.NSUTF8StringEncoding, null)
    const files = JSON.parse(ObjC.unwrap(text)).files
    const plain = /^[A-Za-z0-9_]([A-Za-z0-9 ._()-]*[A-Za-z0-9_()-])?$/
    return Object.keys(files)
        .filter(name => name.split("/").every(part => plain.test(part)) && !/^(settings|manifest|queue|history)\.json$/i.test(name))
        .map(name => files[name].sha256 + "  " + name).join("\n")
}
JS
}

version_in() {  # only for comparing: 1.0 is 3.0 there, because the versions before it went up to 2.11
    /usr/bin/plutil -extract version raw -o - "$1" 2>/dev/null
}

shown_in() {  # what people call it
    /usr/bin/plutil -extract shown raw -o - "$1" 2>/dev/null || version_in "$1"
}

newer() {  # is $1 a newer version than $2?
    [ "$1" != "$2" ] && [ "$(printf '%s\n' "$1" "$2" | sort -t. -k1,1n -k2,2n -k3,3n -k4,4n | tail -1)" = "$1" ]
}

copy_app() {
    local list names old_list="" old_names="" name target folder have
    list="$(listed "$FROM/manifest.json")"
    [ -n "$list" ] || failed "manifest.json can't be read. Download the app again."
    names="$(printf '%s\n' "$list" | cut -c67-)"
    if [ "$FROM" -ef "$APP" ]; then  # run from the installed app: there is nothing to copy
        intact "$list" || stop "Some of the app's files are damaged.
Download the app again, unzip the whole folder and run setup.command from there."
        return
    fi
    while IFS= read -r name; do
        [ -f "$FROM/$name" ] || stop "\"$name\" is missing from this folder.
Download the app again, unzip the whole folder and run setup.command from there."
    done <<< "$names"
    while IFS= read -r name; do
        case "$name" in
            */*) [ -L "$APP/${name%%/*}" ] && stop "The folder \"${name%%/*}\" in the installed app leads somewhere else.
Move it out of $APP, then run setup.command again." ;;
        esac
    done <<< "$names"

    if [ -f "$APP/manifest.json" ]; then
        old_list="$(listed "$APP/manifest.json" 2>/dev/null)"
        old_names="$(printf '%s\n' "$old_list" | cut -c67-)"
        have="$(version_in "$APP/manifest.json")"
        if [ -n "$old_list" ] && newer "$have" "$(version_in "$FROM/manifest.json")" && intact "$old_list"; then
            VERSION="$(shown_in "$APP/manifest.json")"
            echo "You already have version $VERSION, which is newer than this one, so that one stays."
            return
        fi
    fi

    mkdir -p "$APP" || failed
    while IFS= read -r name; do
        target="$APP/$name"
        mkdir -p "$(dirname "$target")" || failed
        # Your own file, with a name the app now needs.
        if [ -e "$target" ] && ! cmp -s "$FROM/$name" "$target" && ! grep -Fxiq -- "$name" <<< "$old_names"; then
            keep_copy "$target"
        fi
        put "$FROM/$name" "$target"
    done <<< "$names"
    while IFS= read -r name; do  # files of the version before that this one doesn't have
        if [ -z "$name" ] || grep -Fxiq -- "$name" <<< "$names"; then continue; fi
        rm -f "${APP:?}/${name:?}"
        folder="$(dirname "$name")"
        while [ "$folder" != . ] && rmdir "${APP:?}/${folder:?}" 2>/dev/null; do folder="$(dirname "$folder")"; done
    done <<< "$old_names"
    put "$FROM/manifest.json" "$APP/manifest.json"  # last, because it says all the others are there
}

intact() {  # is every file of this list in the installed app exactly as it should be?
    (cd "$APP" && printf '%s\n' "$1" | shasum -a 256 -c - >/dev/null 2>&1)
}

put() {
    # cat only copies the contents. Even "cp -X" keeps the mark that a file was downloaded,
    # and with that mark a Mac refuses to open setup.command and uninstall.command.
    { cat "$1" > "$2.updating" && mv -f "$2.updating" "$2"; } || failed
    case "$2" in *.command) chmod 755 "$2" ;; esac
}

keep_copy() {
    local folder base stem ending="" number=1 copy
    folder="$(dirname "$1")"
    base="$(basename "$1")"
    stem="${base%.*}"
    [ "$stem" = "$base" ] || ending=".${base##*.}"
    copy="$folder/$stem (yours)$ending"
    while [ -e "$copy" ]; do
        number=$((number + 1))
        copy="$folder/$stem (yours $number)$ending"
    done
    mv "$1" "$copy" || failed
}

# ---- Magickat Downloader.app ----

ours() {
    [ "$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$1/Contents/Info.plist" 2>/dev/null)" = "$IDENTIFIER" ]
}

make_bundle() {
    local applications="${MAGICKAT_APPLICATIONS:-}" new="$PRIVATE/new-app" contents base stub library linked works_with
    if [ -z "$applications" ]; then
        applications="/Applications"
        [ -w "$applications" ] || applications="$HOME/Applications"
    fi
    mkdir -p "$applications" || failed
    BUNDLE="$applications/$NAME.app"
    if [ -e "$BUNDLE" ] && ! ours "$BUNDLE"; then
        stop "There is already another \"$NAME\" in $applications.
Move it somewhere else, then run setup.command again."
    fi

    rm -rf "${PRIVATE:?}/new-app"
    contents="$new/$NAME.app/Contents"
    mkdir -p "$contents/MacOS" "$contents/Resources" || failed
    put "$APP/logo.icns" "$contents/Resources/logo.icns"
    write_plist > "$contents/Info.plist" || failed

    # Python normally shows its window through a tiny program inside its own Python.app, and then
    # the Dock says "Python". A copy of that program in here makes it say Magickat Downloader.
    base="$("$PYTHON" -c 'import sys; print(sys.base_prefix)')"
    stub="$contents/MacOS/$NAME"
    library="$base/Python"
    works_with="$(cd "$base" && pwd -P)/Python"
    if cp -X "$base/Resources/Python.app/Contents/MacOS/Python" "$stub" 2>/dev/null; then
        chmod 755 "$stub"
        # Homebrew's copy points at one exact version, which is gone after "brew upgrade".
        # These two tools are only real if Apple's command line tools are installed.
        if /usr/bin/xcode-select -p >/dev/null 2>&1; then
            linked="$(otool -L "$stub" 2>/dev/null | sed -n 's/^[[:space:]]*\(.*Python\.framework.*\) (compat.*/\1/p' | head -1)"
            if [ -n "$linked" ] && [ "$linked" != "$library" ] && [ -f "$library" ]; then
                install_name_tool -change "$linked" "$library" "$stub" 2>/dev/null && works_with="$library"
            fi
        fi
        codesign --force --sign - --identifier "$IDENTIFIER" "$stub" 2>/dev/null
        if ! __PYVENV_LAUNCHER__="$VENV/bin/python" "$stub" -I -c 'import webview' >/dev/null 2>&1; then
            echo "NOTE: the Dock will show the app as \"Python\". It works the same."
            rm -f "${stub:?}"
        fi
    fi
    write_launcher "$works_with" > "$contents/MacOS/launcher" || failed
    chmod 755 "$contents/MacOS/launcher"
    codesign --force --sign - "$new/$NAME.app" 2>/dev/null || failed "The app couldn't be signed."

    if [ -e "$BUNDLE" ]; then
        rm -rf "${BUNDLE:?}" || failed "The old app in $applications couldn't be replaced."
    fi
    mv "$new/$NAME.app" "$BUNDLE" || failed
    rmdir "${PRIVATE:?}/new-app"
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
        -f "$BUNDLE" >/dev/null 2>&1
}

write_plist() {
    cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>CFBundleIdentifier</key><string>$IDENTIFIER</string>
	<key>CFBundleName</key><string>$NAME</string>
	<key>CFBundleDisplayName</key><string>$NAME</string>
	<key>CFBundleExecutable</key><string>launcher</string>
	<key>CFBundleIconFile</key><string>logo.icns</string>
	<key>CFBundlePackageType</key><string>APPL</string>
	<key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
	<key>CFBundleShortVersionString</key><string>$VERSION</string>
	<key>CFBundleVersion</key><string>$VERSION</string>
	<key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
	<key>LSArchitecturePriority</key><array><string>arm64</string><string>x86_64</string></array>
	<key>LSMinimumSystemVersion</key><string>12.0</string>
	<key>LSAppNapIsDisabled</key><true/>
	<key>NSHighResolutionCapable</key><true/>
	<key>NSDownloadsFolderUsageDescription</key><string>Your videos and music are saved here.</string>
	<key>NSDesktopFolderUsageDescription</key><string>Only needed if you save your videos and music here.</string>
	<key>NSDocumentsFolderUsageDescription</key><string>Only needed if you save your videos and music here.</string>
	<key>NSRemovableVolumesUsageDescription</key><string>Only needed if you save your videos and music on this disk.</string>
</dict>
</plist>
EOF
}

write_launcher() {
    cat <<'EOF'
#!/bin/bash
# Opens Magickat Downloader. Made by setup.command; the app itself is in the folder below.
EOF
    printf 'LIBRARY=%q  # the Python that the program below belongs to\n' "$1"
    cat <<'EOF'
PRIVATE="$HOME/Library/Application Support/MagickatDownloader"
APP="$PRIVATE/app"
PYTHON="$PRIVATE/venv/bin/python"
HERE="$(cd "$(dirname "$0")" && pwd)"
STUB="$HERE/Magickat Downloader"  # Python under our own name, so the Dock shows the cat

export MAGICKAT_LAUNCHER="$HERE/launcher"  # the app opens this again after repairing itself
# Apps opened from the Dock don't get to see Homebrew, where FFmpeg and Deno are.
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.deno/bin:/usr/bin:/bin:/usr/sbin:/sbin"
unset PYTHONHOME PYTHONPATH __PYVENV_LAUNCHER__

works='import sys; sys.exit(sys.prefix == sys.base_prefix)'  # does it start, with our packages?
if [ -f "$APP/app.py" ] && cd "$APP"; then
    # Checking for the library first avoids a crash report when it is gone.
    if [ -f "$LIBRARY" ] && __PYVENV_LAUNCHER__="$PYTHON" "$STUB" -I -c "$works" >/dev/null 2>&1; then
        export __PYVENV_LAUNCHER__="$PYTHON"
        exec "$STUB" "$APP/app.py" "$@"
    fi
    # Python was upgraded or moved. This way the Dock says "Python", but the app opens.
    if "$PYTHON" -I -c "$works" >/dev/null 2>&1; then
        exec "$PYTHON" "$APP/app.py" "$@"
    fi
fi

text="Some parts of the app are missing, so it can't open. Run setup.command again to repair it. It won't touch your downloads."
if [ -f "$APP/setup.command" ]; then
    answer="$(/usr/bin/osascript -e 'on run words' -e 'activate' \
        -e 'display alert "Magickat Downloader" message (item 1 of words) buttons {"Close", "Show setup.command"} default button 2' \
        -e 'end run' "$text" 2>/dev/null)"
    case "$answer" in *Show*) /usr/bin/open -R "$APP/setup.command" ;; esac
else
    /usr/bin/osascript -e 'on run words' -e 'activate' \
        -e 'display alert "Magickat Downloader" message (item 1 of words)' -e 'end run' "$text" >/dev/null 2>&1
fi
exit 1
EOF
}

# ---- all of it ----

running() {
    local all
    all="$(/bin/ps -axww -o command=)"
    case "$all" in
        *"/$NAME $APP/app.py"*|*"/python $APP/app.py"*|*"/Python $APP/app.py"*) return 0 ;;
    esac
    return 1
}

main() {
    umask 022
    [ "$(uname)" = Darwin ] || stop "This is for a Mac. For Windows, get https://github.com/FiZi117/magickat-downloader"
    [ "$(id -u)" -ne 0 ] || stop "Run setup.command without sudo. It installs the app for the person who runs it."
    [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 12 ] || stop "The app needs macOS 12 or newer."
    FROM="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)" || failed
    [ -f "$FROM/manifest.json" ] || stop "Some of the app's files are missing here. Unzip the whole folder, then run setup.command from there."
    VERSION="$(shown_in "$FROM/manifest.json")"
    [ -n "$VERSION" ] || failed "manifest.json can't be read. Download the app again."
    cd / || failed

    while running; do
        echo "$NAME is open. Close it, then press Enter here."
        read -r || exit 1
    done

    echo "Installing Python, FFmpeg and Deno (skipped if already installed)..."
    install_missing

    echo "Setting up the app..."
    copy_app
    if [ -d "$VENV" ] && ! curl -fsS -o /dev/null --max-time 20 https://pypi.org/simple/pip/; then
        stop "The app's packages can't be downloaded right now, so they were left as they are.
Check your internet, then run setup.command again."
    fi
    # --clear starts from an empty folder, so running setup again also repairs broken packages.
    "$PYTHON" -m venv --clear "$VENV" || failed
    "$VENV/bin/python" -m pip install -U pip -r "$APP/requirements.txt" || failed
    make_bundle

    echo
    echo "Done. Open \"$NAME\" from ${BUNDLE%/*} (the cat icon)."
    if ! [ "$FROM" -ef "$APP" ]; then
        echo "You can delete the folder you downloaded. The app doesn't need it any more."
    fi
}

main
exit
