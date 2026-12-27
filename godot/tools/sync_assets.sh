#!/bin/sh
# Copies the art and audio the Godot client uses from assets/ (the master copy) into godot/assets.
set -e
here=$(cd "$(dirname "$0")" && pwd)
src="$here/../../assets"
dst="$here/../assets"
for dir in cards ranks levels emblems contraband; do
    mkdir -p "$dst/$dir"
    cp "$src/$dir"/*.png "$dst/$dir/"
done
# Level profile pictures (assets/avatars), once there are any
if ls "$src/avatars"/*.png >/dev/null 2>&1; then
    mkdir -p "$dst/avatars"
    cp "$src/avatars"/*.png "$dst/avatars/"
fi
mkdir -p "$dst/sfx"
for f in "$src/sfx"/*.ogg "$src/sfx"/*.wav "$src/sfx"/*.mp3; do
    if [ -e "$f" ]; then cp "$f" "$dst/sfx/"; fi
done
# The 3D models: totems, the foil pack, finishers, arena props (tools/blender). Their textures stay inside them,
# compressed for the graphics card (embedded_image_handling 2, Basis Universal: right for PCs and phones alike)
mkdir -p "$dst/models"
for f in "$src/models"/*.glb; do
    [ -e "$f" ] || continue
    cp "$f" "$dst/models/"
    imp="$dst/models/$(basename "$f").import"
    case "$(basename "$f")" in set_*)     # (the arenas and the turf map: no simpler copies)
        grep -qs 'generate_lods=false' "$imp" || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[params]\n\nmeshes/generate_lods=false\nmeshes/create_shadow_meshes=false\nmeshes/light_baking=0\n' > "$imp"
        continue ;;
    esac
    grep -qs 'embedded_image_handling=2' "$imp" || printf '[remap]\n\nimporter="scene"\ntype="PackedScene"\n\n[params]\n\ngltf/embedded_image_handling=2\n' > "$imp"
done
# What the 3D arenas are built of (tools/blender/make_surfaces.py): lossy
# WebP too, with mipmaps (detect_3d 0: the editor doesn't swap them for the graphics card's kind, five times the size)
for dir in surfaces surfaces/small; do
    mkdir -p "$dst/$dir"
    for f in "$src/$dir"/*.webp; do
        [ -e "$f" ] || continue
        cp "$f" "$dst/$dir/"
        imp="$dst/$dir/$(basename "$f").import"
        grep -qs 'compress_to=0' "$imp" || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.9\nmipmaps/generate=true\ndetect_3d/compress_to=0\n' > "$imp"
    done
done
# What's been filmed: the arenas, the turf map and the rooms behind the menus (film), Story Mode's city (city). Pictures seen big, a
# little smaller than they are; _z.png and _s.png are numbers, not colours; _p.webp and _q.webp the people in them, frame by frame (the rooms' as they are,
# the arenas', which the board shows a little smaller, with mipmaps); _n, _pn and _qn which way it all faces
for dir in film city; do
    mkdir -p "$dst/$dir"
    for f in "$src/$dir"/*.webp "$src/$dir"/*.png; do
        [ -e "$f" ] || continue
        cp "$f" "$dst/$dir/"
        imp="$dst/$dir/$(basename "$f").import"
        case "$(basename "$f")" in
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
mkdir -p "$dst/icons"
for f in "$src"/icons/*.png; do
    [ -e "$f" ] || continue
    cp "$f" "$dst/icons/"
    imp="$dst/icons/$(basename "$f").import"
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.92\nmipmaps/generate=true\n' > "$imp"
done
# Living card art (tools/live_art): each animated card's depth, what's behind it, its cleaned picture; the effects' sheets
mkdir -p "$dst/live"
for f in "$src"/live/*.webp; do
    [ -e "$f" ] || continue
    cp "$f" "$dst/live/"
    imp="$dst/live/$(basename "$f").import"
    case "$(basename "$f")" in *_p.webp|fx.webp|props.webp) mips=true ;; *) mips=false ;; esac
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.85\nmipmaps/generate=%s\ndetect_3d/compress_to=0\n' "$mips" > "$imp"
done
# Veteran cards' metalwork and a hurt leader's marks (tools/blender/render_veterans.py, tools/live_art/make_scars.py): seen at every size, so with mipmaps
mkdir -p "$dst/veteran"
for f in "$src"/veteran/*.webp; do
    [ -e "$f" ] || continue
    cp "$f" "$dst/veteran/"
    imp="$dst/veteran/$(basename "$f").import"
    case "$(basename "$f")" in scars.webp) mode=0 ;; *) mode=1 ;; esac     # (the scars are numbers, not colours)
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=%s\ncompress/lossy_quality=0.88\nmipmaps/generate=true\nprocess/fix_alpha_border=false\ndetect_3d/compress_to=0\n' "$mode" > "$imp"
done
# Everything at the top level except the unused frame art and the menu video (Godot can't play mp4)
for f in "$src"/*.png "$src"/*.mp3; do
    [ "$(basename "$f")" = "Cropped_Frame.png" ] || cp "$f" "$dst/"
done
# The big backdrops (arenas, turf map) are .jpg, imported lossy (WebP) rather than VRAM-compressed:
# a few MB each in the game and its patches instead of ~13
for f in "$src"/*.jpg; do
    [ -e "$f" ] || continue
    cp "$f" "$dst/"
    imp="$dst/$(basename "$f").import"
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.9\nmipmaps/generate=true\n' > "$imp"
done
# The arenas' small copies (tools/make_arena_thumbs.gd: the roulette and the turf map), imported the same way
mkdir -p "$dst/arena_thumbs"
for f in "$src"/arena_thumbs/*.jpg; do
    [ -e "$f" ] || continue
    cp "$f" "$dst/arena_thumbs/"
    imp="$dst/arena_thumbs/$(basename "$f").import"
    [ -e "$imp" ] || printf '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n\ncompress/mode=1\ncompress/lossy_quality=0.9\nmipmaps/generate=true\n' > "$imp"
done
echo "Assets synced to $dst"
