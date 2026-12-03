# CheryStage

English | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md)

A Blender add-on for MMD workflows: keyframe easing, physics baking, and render export.

> [!WARNING]
> This add-on is in early development and still has bugs and rough edges, including:
>
> - Failure to locate model data or motion file paths
> - Easing errors
> - Startup or runtime failures
> - Physics results that differ from original MMD or MMM
> - Bones on some models failing to match, which breaks physics or causes wrong poses
> - Muted physics bone channels in the original action after baking (delete the physics layer to restore them)
> - High memory usage when baking long animations
> - Scene physics (multiple models and scene colliders) still in beta
>
> Back up your `.blend` files before using it, and report problems on [Issues](../../issues).

## Features

- Keyframe easing library: 36 easing presets in the Graph Editor, Dope Sheet, and 3D Viewport sidebars; press `Alt + E` in the Graph Editor or Dope Sheet to open the popup.
- MMD physics bake: bakes physics bones using an external MMD-style Bullet solver ([saba](https://github.com/benikabocha/saba) and [Bullet](https://github.com/bulletphysics/bullet3)). It can read poses directly from Blender actions (streaming poses while simulating) and write results to a separate NLA physics track where an optional adjust layer lets you tweak motion with sparse keyframes. Force fields work in both Single and Scene modes, while multi-model baking and scene colliders are in beta.
- Render export: sets output type, resolution, frame rate (with time stretching), transparent background, and output location.
- Automatic updates: install through the Blender extension repository to get update prompts in Blender when a new version ships.

## Requirements

- Blender 5.0 or newer
- Windows (x64 or ARM64) or macOS (Apple Silicon ARM64 or Intel x64)
- [MMD Tools](https://mmd-blender.fandom.com/wiki/MMD_Tools) for importing models and motions

## Installation

### From the extension repository (recommended for automatic updates)

Repository URL:

```
https://cherysui.github.io/CheryStage/index.json
```

1. Open **Preferences > System** and enable **Allow Online Access**.
2. Go to **Edit > Preferences > Get Extensions**, open the **Repositories** menu at the top right, and select **+** > **Add Remote Repository**.
3. Paste the URL above and enable **Check for Updates on Startup**.
4. Search for **CheryStage** under **Get Extensions** and click **Install**.

When updates ship, Blender shows an update prompt on the **Get Extensions** page.

### From a release archive

Download `CheryStage_vX.Y.Z.zip` from [Releases](../../releases), then open **Edit > Preferences > Get Extensions**, click the top-right menu, and choose **Install from Disk**. Archives installed this way do not update automatically.

If you previously installed from disk and want to switch to the extension repository, uninstall the old version in **Preferences > Add-ons** first.

## Usage

Open the **CheryStage** tab in the 3D Viewport sidebar (`N`). UI labels inside Blender are currently in Chinese.

### MMD physics bake

The panel has two tabs at the top:

| Tab | Purpose |
|---|---|
| Single | Bakes physics for the selected model |
| Scene | Bakes multiple models together with scene colliders (beta) |

For everyday bakes, pick a model, choose a quality preset, and run the bake. Warmup frames, thread count, and frame offset options stay folded under **Advanced** at the bottom.

#### Single

1. Import a model and motion with MMD Tools (either a VMD file or keyframes animated in Blender).
2. Select the model and open the **Single** tab under **MMD Physics Bake**.
3. Pick a motion source and quality preset, then click **Bake Physics**.

| Motion source | Behavior |
|---|---|
| Blender Action (default) | Reads the evaluated pose per frame from Blender, including hand-keyed edits, IK, and constraints |
| VMD File | Reads the raw VMD file directly; runs faster, but ignores edits made in Blender and requires PMX and VMD paths (auto-detected with manual override) |

When baking from a Blender action, the solver reads bones, rigid bodies, and joints directly from the MMD Tools objects in the scene, so you do not need a PMX file and any edits you made to rigid bodies or joints in Blender take effect. It falls back to a PMX file only if the scene has no rigid bodies for that model (for instance, when imported without physics). If physics are already built on the rig, the add-on cleans them automatically before baking.

#### Quality

| Preset | Behavior |
|---|---|
| Classic | Pure MMD-style physics matching defaults in 1.9.0 and earlier; maximum swing, though fast motion can clip or fling bones |
| Standard (default) | Balanced for most motions |
| Intense | Intended for very fast or violent motion; reduces clipping and flinging, and takes roughly 2.5x longer in testing |
| Custom | Lets you adjust the four parameters below |

| Custom parameter | Description |
|---|---|
| Physics rate | Internal physics steps per second; higher values are more stable and slower |
| Follow body | Fraction of the parent body's movement applied directly to hair or skirt chains on each substep; higher values reduce flinging at the cost of less swing (`0` disables following) |
| Solver iterations | Constraint solver iteration count; higher values resist joint angle limit stretching and take longer to bake |
| Smooth fast motion | Moves bone-driven rigid bodies across substeps instead of snapping once per frame to reduce clipping during fast motion |

The solver calculates substep counts automatically from the physics rate and scene frame rate.

#### Scene (beta)

All selected models and colliders run in a single physics world at their current scene positions, and each model's result writes to its own physics layer. The motion source is fixed to Blender Action.

- Models: lists all MMD models in the scene so you can check which ones to include.
- Colliders: any mesh object set to **Passive** in Blender's Rigid Body panel (excluding rigid bodies generated by MMD Tools). Collider shapes follow the Rigid Body panel settings (Box, Sphere, Capsule, Cylinder, Cone, Convex Hull, Mesh) and support animation.
- Inter-model collision: off by default; when enabled, rigid bodies from different models collide with each other.
- Default ground: controls whether the MMD ground plane is enabled.

Scene colliders push the models' rigid bodies, while models do not move the colliders.

#### Force fields

Scene force fields act on physics rigid bodies in both Single and Scene modes.

- Supported types: Wind, Force, Vortex, and Turbulence; point and plane shapes; spherical, tube, and cone falloffs, including min and max distance.
- Force fields support animated strength, location, and orientation, and the rigid body world's effector weights (overall, per type, and effector collection) apply as well.
- When force fields exist in the scene, the panel shows a toggle and a global **Strength** multiplier.
- With VMD File as the motion source, force fields stay fixed at their state on the current frame.

#### Output mode and frame step

Controls above the bake button choose where keyframes go and how densely they are written:

| Option | Behavior |
|---|---|
| Write: Physics Layer (default) | Writes to a separate NLA physics layer without modifying the original action; can be toggled, deleted, or adjusted |
| Write: Action | Writes directly into the original action, replaces physics bone keys within the baked range, keeps keys and handles outside it, and deletes any existing physics layer |
| Frame step | Places one keyframe every N frames (`1` keys every frame, and the last frame is always keyed); larger steps are easier to edit by hand, though they smooth out fast swing details |

#### Animation layers

When writing to the physics layer, baked keyframes go onto an NLA track named `CheryStage 物理层`, and the original action stays untouched.

- You can toggle the physics layer in the panel; disabling it reverts to the original action.
- Baking mutes existing physics-bone channels in the original action instead of deleting them.
- Re-baking replaces the physics layer.
- Deleting the physics layer removes the track and physics action and unmutes the original channels.

#### Adjust layer

Because the physics layer has dense keyframes, direct manual edits are tedious. An adjust layer sits above the physics layer so you can correct physics with a few keyframes:

1. After baking, click **New Adjust Layer** in the panel to enter edit mode for that layer.
2. Adjust physics bones in Pose Mode and insert keyframes; the timeline shows only the adjust layer's keyframes.
3. Click **Done** to return to the regular action.

The adjust layer stores offsets relative to the baked physics (NLA Combine mode), so your edits survive re-bakes. You can toggle or delete the adjust layer independently, and deleting the physics layer leaves the adjust layer intact.

#### Advanced

| Setting | Description |
|---|---|
| Warmup transition / settle frames | Frames used to blend in and let physics settle before recording |
| Physics threads | `0` for auto (up to 8 threads), `1` for single-threaded |
| Auto frame offset / Frame offset | VMD only: aligns VMD frames to Blender frames |

Limitations: Single mode simulates only the selected model's own rigid bodies, so scene collisions require the Scene tab; changing an action requires re-baking; when baking from a Blender action, pose sampling takes roughly 7 ms per frame.

## Build from source

Requires Git, CMake, Python 3, and a C++ toolchain for the target platform (MinGW-w64, llvm-mingw, or MSVC on Windows; Xcode Command Line Tools and Ninja on macOS).

```bash
git clone https://github.com/CherySui/CheryStage.git
cd CheryStage
python tools/build.py                # Build for the current host architecture
python tools/build.py --target all   # Build all targets supported on this host
python tools/pack.py                 # Package a combined multi-platform zip (add --split-platforms for per-platform zips)
```

`build.py` checks out submodules, applies patches in `native/mmdbake/patches/`, and builds the native solver binaries into `chery_stage/mmd_bake/bin/` (`mmdbake-<platform>[.exe]`). `pack.py` outputs `dist/CheryStage_vX.Y.Z.zip`.

To generate and publish the Blender extension repository (GitHub Pages, `gh-pages` branch):

```bash
python tools/repo.py --blender C:/path/to/blender.exe          # Build dist/repo/
python tools/repo.py --blender C:/path/to/blender.exe --push   # Build and push to gh-pages
```

## Directory layout

```
chery_stage/          Blender add-on
native/mmdbake/       Native physics baker (C++)
  patches/            Patches for saba and Bullet
  third_party/        saba and Bullet (git submodules)
tools/                Build, packaging, and repo scripts
```

## License

[GPL-2.0-or-later](LICENSE). Third-party components: saba (MIT), Bullet (zlib).
