#!/bin/sh
# Copies the art and audio the Godot client uses from assets/ (the master copy) into godot/assets.
set -e
here=$(cd "$(dirname "$0")" && pwd)
src="$here/../../assets"
dst="$here/../assets"

# copy <from> <to> <pattern>...: what's new or changed there (another size or another time than its copy's, which keeps its time),
# all in one go; without GNU's find (a Mac), everything
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
there() {     # <folder> <pattern>...: its files, with their sizes and times
    at=$1; shift; named=
    for p in "$@"; do named="$named -o -name $p"; done
    (cd "$at" && find . -maxdepth 1 -type f \( ${named# -o} \) -printf '%f/%s/%T@\n' | sed 's/\.[0-9]*$//' | LC_ALL=C sort)
}
copy() {
    from=$1; to=$2; shift 2
    mkdir -p "$to"
    set -f     # (the patterns are find's)
    if find "$here" -maxdepth 0 -printf '' 2>/dev/null; then
        there "$from" "$@" > "$tmp/from"; there "$to" "$@" > "$tmp/to"
        LC_ALL=C comm -23 "$tmp/from" "$tmp/to" | cut -d/ -f1 > "$tmp/new"
        if [ -s "$tmp/new" ]; then (cd "$from" && xargs -d '\n' cp -p -t "$to" < "$tmp/new"); fi
    else
        for p in "$@"; do find "$from" -maxdepth 1 -type f -name "$p" -exec cp -p {} "$to/" \;; done
    fi
    set +f
}
for dir in cards ranks levels emblems contraband; do
    copy "$src/$dir" "$dst/$dir" '*.png'
done
# Level profile pictures (assets/avatars), once there are any
if [ -d "$src/avatars" ]; then copy "$src/avatars" "$dst/avatars" '*.png'; fi
copy "$src/sfx" "$dst/sfx" '*.ogg' '*.wav' '*.mp3'
# The 3D models: totems, the foil pack, finishers, arena props (tools/blender). Their textures stay inside them,
# compressed for the graphics card (embedded_image_handling 2, Basis Universal: right for PCs and phones alike)
copy "$src/models" "$dst/models" '*.glb'
for f in "$src/models"/*.glb; do
    [ -e "$f" ] || continue
    imp="$dst/models/${f##*/}.import"
    case "${f##*/}" in set_*)     # (the arenas and the turf map: no simpler copies)
        grep -qs 'generate_lods=false' "$imp" || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[params]\n\nmeshes/generate_lods=false\nmeshes/create_shadow_meshes=false\nmeshes/light_baking=0\n' > "$imp"
        continue ;;
    esac
    grep -qs 'embedded_image_handling=2' "$imp" || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[params]\n\ngltf/embedded_image_handling=2\n' > "$imp"
done
# What the 3D arenas are built of (tools/blender/make_surfaces.py): lossy
# WebP too, with mipmaps (detect_3d 0: the editor doesn't swap them for the graphics card's kind, five times the size)
for dir in surfaces surfaces/small; do
    copy "$src/$dir" "$dst/$dir" '*.webp'
    for f in "$src/$dir"/*.webp; do
        [ -e "$f" ] || continue
        imp="$dst/$dir/${f##*/}.import"
        grep -qs 'compress_to=0' "$imp" || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.9\nmipmaps/generate=true\ndetect_3d/compress_to=0\n' > "$imp"
    done
done
# What's been filmed: the arenas, the turf map and the rooms behind the menus (film), Story Mode's city (city). Pictures seen big, a
# little smaller than they are; _z.png and _s.png are numbers, not colours; _p.webp and _q.webp the people in them, frame by frame (the rooms' as they are,
# the arenas', which the board shows a little smaller, with mipmaps); _n, _pn and _qn which way it all faces
for dir in film city; do
    copy "$src/$dir" "$dst/$dir" '*.webp' '*.png'
    for f in "$src/$dir"/*.webp "$src/$dir"/*.png; do
        [ -e "$f" ] || continue
        imp="$dst/$dir/${f##*/}.import"
        case "${f##*/}" in
            *_z.png|*_s.png) mode=0; mips=false; q=0.92 ;;
            *_n.webp|*_pn.webp|*_qn.webp) mode=1; mips=false; q=0.88 ;;
            bg_*_[pq].webp|menu_*_[pq].webp|arena_*_[pq].webp|city_*_p.webp) mode=1; mips=false; q=0.8 ;;
            *_[pq].webp) mode=1; mips=true; q=0.8 ;;
            *) mode=1; mips=true; q=0.92 ;;
        esac
        [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=%s\ncompress/lossy_quality=%s\nmipmaps/generate=%s\ndetect_3d/compress_to=0\n' "$mode" "$q" "$mips" > "$imp"
    done
done
# The small pictures of things (tools/blender/render_icons.py): shown far smaller than they are, so with mipmaps
copy "$src/icons" "$dst/icons" '*.png'
for f in "$src"/icons/*.png; do
    [ -e "$f" ] || continue
    imp="$dst/icons/${f##*/}.import"
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.92\nmipmaps/generate=true\n' > "$imp"
done
# Living card art (tools/live_art): each animated card's depth, what's behind it, its cleaned picture; the effects' sheets
copy "$src/live" "$dst/live" '*.webp'
for f in "$src"/live/*.webp; do
    [ -e "$f" ] || continue
    imp="$dst/live/${f##*/}.import"
    case "${f##*/}" in *_p.webp|fx.webp|props.webp) mips=true ;; *) mips=false ;; esac
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.85\nmipmaps/generate=%s\ndetect_3d/compress_to=0\n' "$mips" > "$imp"
done
# Veteran cards' metalwork and a hurt leader's marks (tools/blender/render_veterans.py, tools/live_art/make_scars.py): seen at every size, so with mipmaps
copy "$src/veteran" "$dst/veteran" '*.webp'
for f in "$src"/veteran/*.webp; do
    [ -e "$f" ] || continue
    imp="$dst/veteran/${f##*/}.import"
    case "${f##*/}" in scars.webp) mode=0 ;; *) mode=1 ;; esac     # (the scars are numbers, not colours)
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=%s\ncompress/lossy_quality=0.88\nmipmaps/generate=true\nprocess/fix_alpha_border=false\ndetect_3d/compress_to=0\n' "$mode" > "$imp"
done
# Everything at the top level except the unused frame art and the menu video (Godot can't play mp4)
copy "$src" "$dst" '*.png' '*.mp3' '*.jpg'
rm -f "$dst/Cropped_Frame.png"
# The big backdrops (arenas, turf map) are .jpg, imported lossy (WebP) rather than VRAM-compressed:
# a few MB each in the game and its patches instead of ~13
for f in "$src"/*.jpg; do
    [ -e "$f" ] || continue
    imp="$dst/${f##*/}.import"
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.9\nmipmaps/generate=true\n' > "$imp"
done
# The arenas' small copies (tools/make_arena_thumbs.gd: the roulette and the turf map), imported the same way
copy "$src/arena_thumbs" "$dst/arena_thumbs" '*.jpg'
for f in "$src"/arena_thumbs/*.jpg; do
    [ -e "$f" ] || continue
    imp="$dst/arena_thumbs/${f##*/}.import"
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.9\nmipmaps/generate=true\n' > "$imp"
done
echo "Assets synced to $dst"
