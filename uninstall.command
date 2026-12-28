#!/bin/bash
# Removes Magickat Downloader from a Mac. Written for the bash 3.2 that every Mac has.
# Everything is in functions, so bash has read the whole file before it deletes itself.

NAME="Magickat Downloader"
IDENTIFIER="com.fizi117.magickat-downloader"  # the same as in setup.command
PRIVATE="${HOME:?}/Library/Application Support/MagickatDownloader"
APP="$PRIVATE/app"

listed() {
    # The files in a manifest.json. Skips names that could lead outside the app's folder.
    /usr/bin/osascript -l JavaScript - "$1" 2>/dev/null <<'JS'
function run(argv) {
    const text = $.NSString.stringWithContentsOfFileEncodingError(argv[0], $.NSUTF8StringEncoding, null)
    const plain = /^[A-Za-z0-9_]([A-Za-z0-9 ._()-]*[A-Za-z0-9_()-])?$/
    return Object.keys(JSON.parse(ObjC.unwrap(text)).files)
        .filter(name => name.split("/").every(part => plain.test(part))).join("\n")
}
JS
}

running() {
    local all
    all="$(/bin/ps -axww -o command=)"
    case "$all" in
        *"/$NAME $APP/app.py"*|*"/python $APP/app.py"*|*"/Python $APP/app.py"*) return 0 ;;
    esac
    return 1
}

remove_bundle() {
    local bundle="$1/$NAME.app"
    [ -e "$bundle" ] || return 0
    [ "$(/usr/bin/plutil -extract CFBundleIdentifier raw -o - "$bundle/Contents/Info.plist" 2>/dev/null)" = "$IDENTIFIER" ] || return 0
    /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister \
        -u "$bundle" >/dev/null 2>&1
    rm -rf "${bundle:?}" || LEFT=1
}

remove_app_files() {
    # Only the app's own files are deleted. Anything else you put there is kept.
    [ -d "$APP" ] || return 0
    local names name folder
    names="$(listed "$APP/manifest.json")"
    [ -n "$names" ] || names="$(listed "$FROM/manifest.json")"
    while IFS= read -r name; do
        [ -n "$name" ] || continue
        case "$name" in */*) [ -L "$APP/${name%%/*}" ] && continue ;; esac  # that folder is somewhere else
        rm -f "${APP:?}/${name:?}" "${APP:?}/${name:?}.updating"
        folder="$(dirname "$name")"
        while [ "$folder" != . ]; do
            rm -f "${APP:?}/${folder:?}/.DS_Store"
            rmdir "${APP:?}/${folder:?}" 2>/dev/null || break
            folder="$(dirname "$folder")"
        done
    done <<< "$names"
    for name in settings queue history manifest; do
        rm -f "${APP:?}/$name.json" "${APP:?}/$name.json.updating"
    done
    rm -f "${APP:?}/.DS_Store"
}

main() {
    local answer="" item
    LEFT=0
    [ "$(id -u)" -ne 0 ] || { echo "Run uninstall.command without sudo."; exit 1; }
    FROM="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
    cd / || exit 1
    echo "This removes $NAME from this Mac:"
    echo "  - the app in your Applications folder"
    echo "  - its settings, its history, its files and its private Python packages"
    echo "Your downloaded videos and music are NOT touched."
    echo "Python, FFmpeg, Deno and Homebrew stay installed."
    echo
    echo "Close the $NAME window before you continue."
    read -r -p "Type Y and press Enter to remove it: " answer
    case "$answer" in
        [Yy]) ;;
        *) echo "Nothing was removed."; exit 0 ;;
    esac
    if running; then
        echo
        echo "The app is still open. Close it and run uninstall.command again. Nothing was removed."
        exit 1
    fi

    if [ -n "${MAGICKAT_APPLICATIONS:-}" ]; then
        remove_bundle "$MAGICKAT_APPLICATIONS"
    else
        remove_bundle "/Applications"
        remove_bundle "$HOME/Applications"
    fi
    if [ "$LEFT" -ne 0 ]; then
        echo
        echo "The app in your Applications folder couldn't be removed. Drag $NAME"
        echo "to the Trash yourself, then run uninstall.command again."
        exit 1
    fi
    remove_app_files
    rm -rf "${PRIVATE:?}/venv" "${PRIVATE:?}/new-app" "${PRIVATE:?}"/update-* || LEFT=1  # update-*: from versions with an Update button
    # What macOS itself keeps for each app: window positions and web caches.
    for item in "Caches/$IDENTIFIER" "WebKit/$IDENTIFIER" "HTTPStorages/$IDENTIFIER" \
                "Saved Application State/$IDENTIFIER.savedState" "Preferences/$IDENTIFIER.plist"; do
        rm -rf "${HOME:?}/Library/${item:?}" 2>/dev/null
    done
    rm -f "${PRIVATE:?}/.DS_Store"
    rmdir "${APP:?}" 2>/dev/null
    rmdir "${PRIVATE:?}" 2>/dev/null

    echo
    if [ "$LEFT" -ne 0 ]; then
        echo "Some files couldn't be removed. Close the app and run uninstall.command again."
        exit 1
    fi
    echo "$NAME has been removed. If the cat is still in the Dock, drag it out."
    if [ -d "$PRIVATE" ]; then
        echo "Files you added yourself were kept. They are in:"
        echo "  $PRIVATE"
    fi
}

main
exit
