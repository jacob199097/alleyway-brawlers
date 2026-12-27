# Copies the art and audio the Godot client uses from assets/ (the master copy) into godot/assets.
# Run from anywhere:  powershell -ExecutionPolicy Bypass -File godot/tools/sync_assets.ps1
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot '..\..\assets'
$dst = Join-Path $PSScriptRoot '..\assets'

foreach ($dir in 'cards', 'ranks', 'levels', 'emblems', 'contraband') {
    New-Item -ItemType Directory -Force (Join-Path $dst $dir) | Out-Null
    Copy-Item (Join-Path $src "$dir\*.png") (Join-Path $dst $dir) -Force
}
# Level profile pictures (assets\avatars), once there are any
if (Get-ChildItem (Join-Path $src 'avatars\*.png') -ErrorAction SilentlyContinue) {
    New-Item -ItemType Directory -Force (Join-Path $dst 'avatars') | Out-Null
    Copy-Item (Join-Path $src 'avatars\*.png') (Join-Path $dst 'avatars') -Force
}
New-Item -ItemType Directory -Force (Join-Path $dst 'sfx') | Out-Null
Copy-Item (Join-Path $src 'sfx\*') (Join-Path $dst 'sfx') -Include '*.ogg', '*.wav', '*.mp3' -Force
# The big backdrops (arenas, turf map) are .jpg, imported lossy (WebP) rather than VRAM-compressed:
# a few MB each in the game and its patches instead of ~13
foreach ($f in Get-ChildItem (Join-Path $src '*.jpg')) {
    Copy-Item $f.FullName $dst -Force
    $imp = Join-Path $dst ($f.Name + '.import')
    if (-not (Test-Path $imp)) {
        [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=1`ncompress/lossy_quality=0.9`nmipmaps/generate=true`n")
    }
}
# The arenas' small copies (tools/make_arena_thumbs.gd: the roulette and the turf map), imported the same way
New-Item -ItemType Directory -Force (Join-Path $dst 'arena_thumbs') | Out-Null
foreach ($f in Get-ChildItem (Join-Path $src 'arena_thumbs\*.jpg')) {
    Copy-Item $f.FullName (Join-Path $dst 'arena_thumbs') -Force
    $imp = Join-Path $dst ('arena_thumbs\' + $f.Name + '.import')
    if (-not (Test-Path $imp)) {
        [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=1`ncompress/lossy_quality=0.9`nmipmaps/generate=true`n")
    }
}
# The 3D models: totems, the foil pack, finishers, arena props (tools/blender). Their textures stay inside them,
# compressed for the graphics card (embedded_image_handling 2, Basis Universal: right for PCs and phones alike)
New-Item -ItemType Directory -Force (Join-Path $dst 'models') | Out-Null
foreach ($f in Get-ChildItem (Join-Path $src 'models\*.glb')) {
    Copy-Item $f.FullName (Join-Path $dst 'models') -Force
    $imp = Join-Path $dst ('models\' + $f.Name + '.import')
    if ($f.Name -like 'set_*') {   # (the arenas and the turf map: no simpler copies)
        if (-not (Test-Path $imp) -or -not (Select-String -Path $imp -Pattern 'generate_lods=false' -Quiet)) {
            [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"scene`"`ntype=`"PackedScene`"`n`n[params]`n`nmeshes/generate_lods=false`nmeshes/create_shadow_meshes=false`nmeshes/light_baking=0`n")
        }
        continue
    }
    if (-not (Test-Path $imp) -or -not (Select-String -Path $imp -Pattern 'embedded_image_handling=2' -Quiet)) {
        [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"scene`"`ntype=`"PackedScene`"`n`n[params]`n`ngltf/embedded_image_handling=2`n")
    }
}
# What the 3D arenas are built of (tools/blender/make_surfaces.py): lossy
# WebP too, with mipmaps (detect_3d 0: the editor doesn't swap them for the graphics card's kind, five times the size)
foreach ($dir in 'surfaces', 'surfaces\small') {
    New-Item -ItemType Directory -Force (Join-Path $dst $dir) | Out-Null
    foreach ($f in Get-ChildItem (Join-Path $src "$dir\*.webp") -ErrorAction SilentlyContinue) {
        Copy-Item $f.FullName (Join-Path $dst $dir) -Force
        $imp = Join-Path $dst "$dir\$($f.Name).import"
        if (-not (Test-Path $imp) -or -not (Select-String -Path $imp -Pattern 'compress_to=0' -Quiet)) {
            [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=1`ncompress/lossy_quality=0.9`nmipmaps/generate=true`ndetect_3d/compress_to=0`n")
        }
    }
}
# What's been filmed: the arenas, the turf map and the rooms behind the menus (film), Story Mode's city (city). Pictures seen big, a
# little smaller than they are; _z.png and _s.png are numbers, not colours; _p.webp and _q.webp the people in them, frame by frame (the rooms' as they are,
# the arenas', which the board shows a little smaller, with mipmaps); _n, _pn and _qn which way it all faces
foreach ($dir in 'film', 'city') {
    $film = Join-Path $dst $dir
    New-Item -ItemType Directory -Force $film | Out-Null
    foreach ($f in Get-ChildItem (Join-Path $src "$dir\*") -Include *.webp, *.png -ErrorAction SilentlyContinue) {
        Copy-Item $f.FullName $film -Force
        $imp = Join-Path $film "$($f.Name).import"
        $mode, $mips, $q = if ($f.Name -match '_[zs]\.png$') { 0, 'false', '0.92' } elseif ($f.Name -match '_[pq]?n\.webp$') { 1, 'false', '0.88' } elseif ($f.Name -match '^(bg|menu|arena|city)_.*_[pq]\.webp$') { 1, 'false', '0.8' } elseif ($f.Name -match '_[pq]\.webp$') { 1, 'true', '0.8' } else { 1, 'true', '0.92' }
        if (-not (Test-Path $imp)) {
            [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=$mode`ncompress/lossy_quality=$q`nmipmaps/generate=$mips`ndetect_3d/compress_to=0`n")
        }
    }
}
# The small pictures of things (tools/blender/render_icons.py): shown far smaller than they are, so with mipmaps
$icons = Join-Path $dst 'icons'
New-Item -ItemType Directory -Force $icons | Out-Null
foreach ($f in Get-ChildItem (Join-Path $src 'icons\*.png') -ErrorAction SilentlyContinue) {
    Copy-Item $f.FullName $icons -Force
    $imp = Join-Path $icons "$($f.Name).import"
    if (-not (Test-Path $imp)) {
        [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=1`ncompress/lossy_quality=0.92`nmipmaps/generate=true`n")
    }
}
# Living card art (tools/live_art): each animated card's depth, what's behind it, its cleaned picture; the effects' sheets
$live = Join-Path $dst 'live'
New-Item -ItemType Directory -Force $live | Out-Null
foreach ($f in Get-ChildItem (Join-Path $src 'live\*.webp') -ErrorAction SilentlyContinue) {
    Copy-Item $f.FullName $live -Force
    $imp = Join-Path $live "$($f.Name).import"
    $mips = if ($f.Name -like '*_p.webp' -or $f.Name -in 'fx.webp', 'props.webp') { 'true' } else { 'false' }
    if (-not (Test-Path $imp)) {
        [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=1`ncompress/lossy_quality=0.85`nmipmaps/generate=$mips`ndetect_3d/compress_to=0`n")
    }
}
# Veteran cards' metalwork and scars (tools/blender/render_veterans.py, tools/live_art/make_scars.py): seen at every size, so with mipmaps
$vet = Join-Path $dst 'veteran'
New-Item -ItemType Directory -Force $vet | Out-Null
foreach ($f in Get-ChildItem (Join-Path $src 'veteran\*.webp') -ErrorAction SilentlyContinue) {
    Copy-Item $f.FullName $vet -Force
    $imp = Join-Path $vet "$($f.Name).import"
    $mode = if ($f.Name -eq 'scars.webp') { 0 } else { 1 }     # (the scars are numbers, not colours)
    if (-not (Test-Path $imp)) {
        [IO.File]::WriteAllText($imp, "[remap]`n`nimporter=`"texture`"`ntype=`"CompressedTexture2D`"`n`n[params]`n`ncompress/mode=$mode`ncompress/lossy_quality=0.88`nmipmaps/generate=true`nprocess/fix_alpha_border=false`ndetect_3d/compress_to=0`n")
    }
}
# Everything at the top level except the unused frame art and the menu video (Godot can't play mp4)
Get-ChildItem $src -File | Where-Object { $_.Extension -in '.png', '.mp3' -and $_.Name -ne 'Cropped_Frame.png' } |
    Copy-Item -Destination $dst -Force
Write-Host "Assets synced to $((Resolve-Path $dst).Path)"
