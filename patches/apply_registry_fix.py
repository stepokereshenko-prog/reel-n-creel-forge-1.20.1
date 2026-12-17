from pathlib import Path

root = Path('.')
mod = root / 'src/main/java/io/github/esclovrrivulet/creel/CreelMod.java'
forge = root / 'src/main/java/io/github/esclovrrivulet/creel/CreelForge.java'
compat = root / 'src/main/java/io/github/esclovrrivulet/creel/compat/Compat.java'

s = mod.read_text(encoding='utf-8')
if 'public interface DeferredRegistrar<T>' not in s:
    marker = '''    public interface Registrar<T> {
        void register(ResourceLocation id, T value);
    }
'''
    assert marker in s, 'Registrar declaration not found'
    s = s.replace(marker, marker + '''
    @FunctionalInterface
    public interface DeferredRegistrar<T> {
        void register(ResourceLocation id, Supplier<T> value);
    }
''', 1)

if 'import java.util.function.Supplier;' not in s:
    marker = 'import java.util.Map;\n'
    assert marker in s, 'Map import not found'
    s = s.replace(marker, marker + 'import java.util.function.Supplier;\n', 1)

start = s.index('    public static void registerEntityTypes(')
end = s.index('    public static List<SpawnPlacement> spawnPlacements()', start)
s = s[:start] + '''    public static void registerEntityTypes(DeferredRegistrar<EntityType<?>> registrar) {
        for (Species species : FishTable.ALL) {
            ResourceLocation id = new ResourceLocation(MOD_ID, species.id());
            registrar.register(id, () -> {
                EntityType<FishEntity> type = EntityType.Builder.of(FishEntity::new, MobCategory.MISC)
                    .sized(species.width(), species.height())
                    .clientTrackingRange(4).build(id.toString());
                FISH.put(species.id(), type);
                return type;
            });
        }
    }

''' + s[end:]

start = s.index('    public static void registerItems(')
end = s.index('    public static void registerCreativeTab(', start)
s = s[:start] + '''    public static void registerItems(DeferredRegistrar<Item> registrar) {
        // Item suppliers are deliberately deferred: fish entities must already be
        // registered before spawn eggs and the fish bucket are constructed.
        for (Species species : FishTable.ALL) {
            ResourceLocation egg = new ResourceLocation(MOD_ID, species.egg());
            registrar.register(egg, () -> {
                Item item = Compat.spawnEgg(() -> FISH.get(species.id()), new Item.Properties());
                EGGS.add(item);
                return item;
            });
        }

        ResourceLocation bucket = new ResourceLocation(MOD_ID, "fish_bucket");
        registrar.register(bucket, () -> {
            FISH_BUCKET = new FishBucketItem(new Item.Properties().stacksTo(1));
            return FISH_BUCKET;
        });

        for (RodTable.Rod rod : RodTable.ALL) {
            ResourceLocation id = new ResourceLocation(MOD_ID, rod.id());
            registrar.register(id, () -> {
                Item item = new CastingRodItem(rod, new Item.Properties().durability(rod.durability()));
                RODS.put(rod.id(), item);
                return item;
            });
        }

        registrar.register(new ResourceLocation(MOD_ID, "fish_morsel"), () -> {
            FISH_MORSEL = new Item(new Item.Properties().food(food(1, 0.1F)));
            return FISH_MORSEL;
        });
        registrar.register(new ResourceLocation(MOD_ID, "cooked_fish_morsel"), () -> {
            COOKED_FISH_MORSEL = new Item(Compat.quickFood(new Item.Properties(), food(2, 0.6F)));
            return COOKED_FISH_MORSEL;
        });
        registrar.register(new ResourceLocation(MOD_ID, "raw_fish"), () -> {
            RAW_FISH = new Item(new Item.Properties().food(food(2, 0.1F)));
            return RAW_FISH;
        });
        registrar.register(new ResourceLocation(MOD_ID, "fish_steak"), () -> {
            FISH_STEAK = new Item(new Item.Properties().food(food(5, 0.6F)));
            return FISH_STEAK;
        });
    }

''' + s[end:]
mod.write_text(s, encoding='utf-8')

s = forge.read_text(encoding='utf-8')
s2 = s.replace(
    'CreelMod.registerEntityTypes((id, value) -> ENTITIES.register(id.getPath(), () -> value));',
    'CreelMod.registerEntityTypes((id, supplier) -> ENTITIES.register(id.getPath(), supplier));'
).replace(
    'CreelMod.registerItems((id, value) -> ITEMS.register(id.getPath(), () -> value));',
    'CreelMod.registerItems((id, supplier) -> ITEMS.register(id.getPath(), supplier));'
)
assert s2 != s, 'Expected Forge registration calls were not found'
assert 'ENTITIES.register(id.getPath(), supplier)' in s2
assert 'ITEMS.register(id.getPath(), supplier)' in s2
forge.write_text(s2, encoding='utf-8')
 
# Spawn eggs must hold a supplier because Forge may construct the item registry
# before the EntityType registry has populated the FISH lookup map.
s = compat.read_text(encoding='utf-8')
if 'import net.minecraftforge.common.ForgeSpawnEggItem;' not in s:
    marker = 'import net.minecraft.world.item.SpawnEggItem;\n'
    assert marker in s, 'SpawnEggItem import not found in Compat.java'
    s = s.replace(marker, marker + 'import net.minecraftforge.common.ForgeSpawnEggItem;\n', 1)
old = '''    public static SpawnEggItem spawnEgg(EntityType<? extends Mob> type, Item.Properties properties) {
        return new SpawnEggItem(type, 0xFFFFFF, 0xFFFFFF, properties);
    }'''
new = '''    public static SpawnEggItem spawnEgg(Supplier<? extends EntityType<? extends Mob>> type, Item.Properties properties) {
        return new ForgeSpawnEggItem(type, 0xFFFFFF, 0xFFFFFF, properties);
    }'''
if old in s:
    s = s.replace(old, new, 1)
elif new not in s:
    raise AssertionError('spawnEgg helper signature not found')
if 'import java.util.function.Supplier;' not in s:
    marker = 'import java.util.'
    idx = s.find(marker)
    if idx < 0:
        s = s.replace('import net.minecraftforge.common.ForgeSpawnEggItem;\n',
                      'import net.minecraftforge.common.ForgeSpawnEggItem;\nimport java.util.function.Supplier;\n', 1)
    else:
        s = s[:idx] + 'import java.util.function.Supplier;\n' + s[idx:]
compat.write_text(s, encoding='utf-8')
print('Applied deferred entity and supplier-backed spawn egg registration fix.')

# Fix held-item model ResourceLocations. Minecraft's item model loader already
# prefixes models/item/, so IDs must start with held/, not item/held/.
java_files = list((root / 'src/main/java').rglob('*.java'))
held_rewrites = 0
for path in java_files:
    source = path.read_text(encoding='utf-8')
    fixed = source.replace('"item/held/', '"held/').replace('"item/held"', '"held"')
    if fixed != source:
        held_rewrites += source.count('"item/held/')
        path.write_text(fixed, encoding='utf-8')
if held_rewrites == 0:
    print('WARNING: no item/held/ Java string literals found; verify held model ID construction.')
else:
    print(f'Corrected {held_rewrites} held-model ResourceLocation string(s).')

# Minecraft block/item model JSON only permits these element rotation angles.
allowed_angles = (-45.0, -22.5, 0.0, 22.5, 45.0)
model_root = root / 'src/main/resources/assets/creel/models'
changed_json = 0
changed_angles = []
if model_root.exists():
    for path in model_root.rglob('*.json'):
        import json
        data = json.loads(path.read_text(encoding='utf-8'))
        changed = False
        for element_index, element in enumerate(data.get('elements', [])):
            rotation = element.get('rotation')
            if isinstance(rotation, dict) and isinstance(rotation.get('angle'), (int, float)):
                original = float(rotation['angle'])
                nearest = min(allowed_angles, key=lambda value: abs(value - original))
                if abs(original - nearest) > 1e-9:
                    rotation['angle'] = nearest
                    changed = True
                    changed_angles.append((str(path.relative_to(root)), element_index, original, nearest))
        if changed:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\\n', encoding='utf-8')
            changed_json += 1
print(f'Normalized invalid model rotation angles in {changed_json} JSON file(s); {len(changed_angles)} angle(s) changed.')
for entry in changed_angles[:30]:
    print('  rotation:', *entry)

