r"""
UAH Skill Genesis & Self-Documenting Wisdom Synthesizer.
Automatically discovers, formalizes, and persists novel architectural techniques, CSG formulas,
and gametype configurations into the lifelong SQLite memory store.
"""

import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .logger import get_logger
from .memory_engine import MemoryEngine

logger = get_logger("SkillGenesis", "skill_genesis.log")


class SkillGenesis:
    """Discovers, refines, and registers novel procedural architectural skills and design patterns."""

    def __init__(self, memory_engine: Optional[MemoryEngine] = None):
        self.memory_engine = memory_engine or MemoryEngine()
        self._seed_standard_skills()

    def _seed_standard_skills(self) -> None:
        """Ensures foundational Unreal Agent skills are seeded and graph-indexed."""
        existing = self.memory_engine.query_wisdom("unrealed_viewport_setup", category="skill_viewport")
        if not existing:
            self.distill_and_register_skill(
                skill_name="unrealed_viewport_setup",
                category="viewport",
                description="World-class default 4-viewport layout: Top XY, Front XZ, Side YZ scaled to full extents above Dynamic Light 3D viewport.",
                parameters={
                    "layout": "3_top_ortho_1_bottom_dynamic_light",
                    "top_quadrants": ["top", "front", "side"],
                    "bottom_quadrant": "dynamic_light",
                },
                command_template=["MODE DYNAMICLIGHT", "CAMERA ALIGN", "VIEWPORT REDRAW"],
                tags="viewport,layout,dynamic_light,ortho,standards",
            )
            self.memory_engine.record_graph_node(
                "skill:unrealed_viewport_setup",
                "skill",
                "UnrealEd Standard 4-Viewport Setup",
                {"category": "viewport", "status": "active"},
            )

        existing_valley = self.memory_engine.query_wisdom("valley_fortress_synthesis", category="skill_world_design")
        if not existing_valley:
            self.distill_and_register_skill(
                skill_name="valley_fortress_synthesis",
                category="world_design",
                description="Synthesizes the complete Valley Fortress outdoor world with parallax skybox, mountain terraces, waterfalls, dual bridges, and fortified keep.",
                parameters={
                    "reference_image": "Builderbutton_valley_01.jpg",
                    "skybox_z": 4608,
                    "fortress_towers": 4,
                    "bridges": ["lower_stone_arch", "upper_timber_drawbridge"],
                },
                command_template=[
                    "BRUSH IMPORT FILE=ValleyMain.t3d",
                    "BRUSH SUBTRACT",
                    "BRUSH IMPORT FILE=CastleKeep.t3d",
                    "BRUSH ADD",
                    "MAP REBUILD",
                ],
                tags="valley,fortress,skybox,waterfall,bridges,castle",
            )
            self.memory_engine.record_graph_node(
                "skill:valley_fortress_synthesis",
                "skill",
                "Valley Fortress World Synthesis",
                {"category": "world_design", "reference": "Builderbutton_valley_01.jpg"},
            )

        existing_moonbase = self.memory_engine.query_wisdom("moonbase_crater_synthesis", category="skill_world_design")
        if not existing_moonbase:
            self.distill_and_register_skill(
                skill_name="moonbase_crater_synthesis",
                category="world_design",
                description="Synthesizes the Moonbase Crater orbital outpost world matching Builderbutton_moonbase_01.jpg with nebula/Earth skybox, crater rim peaks, geodesic command hub dome, 4 habitat arms, elevated starfighter landing pad, and industrial grating catwalk.",
                parameters={
                    "reference_image": "Builderbutton_moonbase_01.jpg",
                    "skybox_z": 4096,
                    "hub_dome": True,
                    "habitat_arms": 4,
                    "landing_pad": "east_starfighter_truss_pad",
                },
                command_template=[
                    "MAP IMPORT FILE=\"MoonbaseCrater_Complete.t3d\"",
                    "MAP REBUILD",
                    "PATHS BUILD",
                    "FLUSH",
                ],
                tags="moonbase,crater,orbital,dome,starfighter,spacefx,3d_printer",
            )
            self.memory_engine.record_graph_node(
                "skill:moonbase_crater_synthesis",
                "skill",
                "Moonbase Crater World Synthesis",
                {"category": "world_design", "reference": "Builderbutton_moonbase_01.jpg"},
            )

        existing_desert = self.memory_engine.query_wisdom("desert_ruins_synthesis", category="skill_world_design")
        if not existing_desert:
            self.distill_and_register_skill(
                skill_name="desert_ruins_synthesis",
                category="world_design",
                description="Synthesizes the Desert Ruins sandstone canyon world matching Builderbutton_desert_01.jpg with isolated desert skybox, stepped East Pharaonic temple and twin staircases, foreground pavilion, arched north canyon aqueduct, 2-tier West colonnade galleries, and dual circular oasis water wells.",
                parameters={
                    "reference_image": "Builderbutton_desert_01.jpg",
                    "skybox_z": 4608,
                    "oasis_wells": 2,
                    "temple_staircases": 2,
                    "colonnade_tiers": 2,
                },
                command_template=[
                    "MAP IMPORT FILE=\"DesertRuins_Complete.t3d\"",
                    "MAP REBUILD",
                    "PATHS BUILD",
                    "FLUSH",
                ],
                tags="desert,ruins,canyon,temple,aqueduct,oasis,egypt,3d_printer",
            )
            self.memory_engine.record_graph_node(
                "skill:desert_ruins_synthesis",
                "skill",
                "Desert Ruins World Synthesis",
                {"category": "world_design", "reference": "Builderbutton_desert_01.jpg"},
            )

        existing_3dp = self.memory_engine.query_wisdom("unrealed_3d_printer_pipeline", category="skill_compilation")
        if not existing_3dp:
            self.distill_and_register_skill(
                skill_name="unrealed_3d_printer_pipeline",
                category="compilation",
                description="Monolithic 3D-printer T3D synthesis, integer-grid watertight validation, deprecated texture aliasing, atomic MAP IMPORT compilation, and iterative log-driven self-healing loop.",
                parameters={
                    "integer_grid_enforcement": True,
                    "zero_default_texture": True,
                    "atomic_monolithic_import": True,
                    "max_self_heal_passes": 3,
                },
                command_template=[
                    "OBJ LOAD FILE=..\\Textures\\GenEarth.utx PACKAGE=GenEarth",
                    "OBJ LOAD FILE=..\\Textures\\ShaneDay.utx PACKAGE=ShaneDay",
                    "MAP IMPORT FILE=\"<World>_Complete.t3d\"",
                    "MAP CHECK",
                    "MAP REBUILD",
                    "PATHS BUILD",
                    "FLUSH",
                ],
                tags="3d_printer,watertight,t3d,compile,self_heal,ut99",
            )
            self.memory_engine.record_graph_node(
                "skill:unrealed_3d_printer_pipeline",
                "skill",
                "UnrealEd 3D-Printer Monolithic Pipeline",
                {"category": "compilation", "standard": "UAH-3DP-v1"},
            )

        existing_skybox = self.memory_engine.query_wisdom("ut99_skybox_showcase_generator", category="skill_world_design")
        if not existing_skybox:
            self.distill_and_register_skill(
                skill_name="ut99_skybox_showcase_generator",
                category="world_design",
                description="Generates 5 UT99/GOTY Skybox Showcase environments (day, night, space, alien, hellfire) featuring an isolated panoramic SkyZone chamber, 1536x1536x128 observation deck, and sky-informed PlayerStart key/bounce/zenith lighting.",
                parameters={
                    "presets": ["day", "night", "space", "alien", "hellfire"],
                    "platform_width": 1536,
                    "platform_length": 1536,
                    "platform_thickness": 128,
                    "sky_informed_lighting": True,
                },
                command_template=[
                    "MAP IMPORT FILE=\"SkyboxShowcase_<Preset>_Complete.t3d\"",
                    "MAP REBUILD",
                    "PATHS BUILD",
                    "FLUSH",
                ],
                tags="skybox,skyzone,day,night,space,alien,hellfire,lighting,3d_printer",
            )
            self.memory_engine.record_graph_node(
                "skill:ut99_skybox_showcase_generator",
                "skill",
                "UT99 5-Environment Skybox Showcase Generator",
                {"category": "world_design", "presets": 5, "standard": "UAH-3DP-v1"},
            )

    def record_skill_training_event(
        self,
        skill_name: str,
        build_id: str,
        success: bool = True,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Records a continuous training event linking a build to an applied skill."""
        node_id = f"training:{skill_name}:{build_id}"
        payload = {
            "skill_name": skill_name,
            "build_id": build_id,
            "success": success,
            "metrics": metrics or {},
            "timestamp": time.time(),
        }
        ok = self.memory_engine.record_graph_node(node_id, "training_event", f"Training on {skill_name}", payload)
        ok = self.memory_engine.record_graph_edge(f"build:{build_id}", "trained_on_skill", f"skill:{skill_name}") and ok
        ok = self.memory_engine.record_graph_edge(node_id, "evaluates_skill", f"skill:{skill_name}") and ok
        return ok


    def distill_and_register_skill(
        self,
        skill_name: str,
        category: str,
        description: str,
        parameters: Dict[str, Any],
        command_template: List[str],
        tags: str = "",
        confidence: float = 1.0,
    ) -> bool:
        """Formalizes a newly generated level design technique into a persistent skill."""
        skill_payload = {
            "skill_name": skill_name,
            "category": category,
            "description": description,
            "parameters": parameters,
            "command_template": command_template,
            "created_at": time.time(),
        }

        content_str = json.dumps(skill_payload, indent=2)
        success = self.memory_engine.record_wisdom(
            category=f"skill_{category}",
            title=skill_name,
            content=content_str,
            tags=f"skill,{tags}",
            confidence=confidence,
        )

        if success:
            logger.info(f"SkillGenesis successfully recorded new skill: '{skill_name}' ({category})")
        else:
            logger.error(f"SkillGenesis failed to record skill: '{skill_name}'")

        return success

    def list_learned_skills(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """Queries all learned and registered procedural skills."""
        query = f"skill_{category}" if category else "skill_"
        results = self.memory_engine.query_wisdom(query, limit=50)

        skills = []
        for r in results:
            try:
                data = json.loads(r["content"])
                data["id"] = r["id"]
                data["confidence"] = r["confidence"]
                skills.append(data)
            except Exception:
                pass
        return skills
