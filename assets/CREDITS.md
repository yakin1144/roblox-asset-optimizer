# Asset credits and licences

Everything in `assets/` may be redistributed. Nothing here is a purchased or
"free to use but don't reupload" asset; those are linked from
`references/resources.md` instead.

| Folder | Source | Licence | Credit |
|---|---|---|---|
| `vfx/generated/` | Made by `scripts/rbx_vfx.py` (procedural, from code) | CC0 1.0 (public domain) | None needed |
| `sfx/generated/` | Made by `scripts/rbx_sfx.py` (synthesised, from code) | CC0 1.0 (public domain) | None needed |
| `vfx/kenney-particle-pack/` | Particle Pack 1.1 by Kenney Vleugels, https://kenney.nl/assets/particle-pack (copied from the CC0 mirror https://github.com/Calinou/kenney-particle-pack) | CC0 1.0, see `License.txt` | Optional: "Kenney (www.kenney.nl)" |

Regenerate the generated folders any time:
```bash
python scripts/rbx_vfx.py library --out assets/vfx/generated
python scripts/rbx_sfx.py library --out assets/sfx/generated --format ogg
```

## Using these in Roblox
1. Studio: View > Asset Manager > Import (PNG for VFX, OGG for audio), or the
   Creator Dashboard. Copy each asset ID.
2. VFX: paste IDs into `assets/vfx/generated/VFXPresets.luau` (`ids` table) and
   `VFXPresets.build("slash")` returns a configured ParticleEmitter. Each
   sheet's `.json` lists its recommended settings.
3. SFX: play with `luau/SFXKit.luau` (`SFXKit.playAt(id, part)`).
