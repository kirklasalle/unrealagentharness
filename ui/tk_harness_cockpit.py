r"""
Native Win32 Multi-Engine AI Agent In-Editor Cockpit for Standalone Agent Harness.
Supports Unreal Tournament 99 GOTY, UTron Total Conversion Mod, UT2003, and UT2004.
Pure Python & Tkinter: 100% native, zero Chromium/WebView2/Microsoft dependencies.
"""

import ctypes
import json
import os
import sys
import hashlib
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Optional

# Ensure repository root is in sys.path BEFORE importing core
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import core.bootstrap
from core.config_manager import ConfigManager
from core.engine_controller import EngineController
from core.llm_engine import LLMEngine
from core.logger import get_logger, set_global_log_level, flush_all_logs, write_crash_report, setup_global_exception_handlers
from core.nexus_bridge import NexusBridge
from core.update_engine import UpdateEngine
from ui.palette_ut99_utron import get_ut99_utron_palette
from ui.palette_ut99_goty import get_ut99_goty_palette
from ui.palette_ut2004 import get_ut2004_palette
from ui.settings_dialog import SettingsDialog

try:
    import win32con
    import win32gui
    import win32process
    HAS_PYWIN32 = True
except ImportError:
    HAS_PYWIN32 = False

logger = get_logger("HarnessCockpit", "harness_ui.log")


class StandaloneHarnessCockpit(tk.Tk):
    """The Master Multi-Engine AI Level Designer Cockpit."""

    def __init__(self, engine_id: Optional[str] = None):
        super().__init__()

        self.config_mgr = ConfigManager()
        if engine_id:
            self.config_mgr.set_active_engine_id(engine_id)

        self.controller = EngineController(self.config_mgr)
        self.nexus = NexusBridge()
        self.llm_engine = LLMEngine(self.config_mgr, self.controller, self.nexus)

        self.title("⚡ Unreal Tournament AI Agent Harness — Universal Multi-Engine")
        self.geometry("1160x760")
        self.minsize(920, 620)
        self.configure(bg="#0b0e14")

        self.chat_history: List[Dict[str, str]] = []
        self.chat_artifacts: List[Dict[str, Any]] = []
        self.world_build_buttons: Dict[str, tk.Button] = {}
        self.skybox_build_buttons: Dict[str, tk.Button] = {}
        self.is_docked = False

        self._build_ui()
        self._switch_and_initialize_engine(self.config_mgr.get_active_engine_id(), force_recheck=False, is_startup=True)
        self._start_status_poll_thread()
        self._start_update_check_thread()

        logger.info("StandaloneHarnessCockpit UI initialized.")

    def _configure_styles(self):
        """Configures unified dark-slate ttk styles for tabs, comboboxes, and scrollbars."""
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("TNotebook", background="#0b0e14", borderwidth=0, tabmargins=[2, 4, 2, 0])
        style.configure(
            "TNotebook.Tab",
            background="#1e293b",
            foreground="#cbd5e1",
            padding=[10, 5],
            font=("Segoe UI", 8, "bold"),
            borderwidth=0,
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", "#0f172a"), ("active", "#334155")],
            foreground=[("selected", "#38bdf8"), ("active", "#f8fafc")],
        )
        style.configure(
            "TCombobox",
            fieldbackground="#1e293b",
            background="#1e293b",
            foreground="#f8fafc",
            arrowcolor="#38bdf8",
            borderwidth=1,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#1e293b")],
            foreground=[("readonly", "#f8fafc")],
            selectbackground=[("readonly", "#0284c7")],
        )
        style.configure(
            "Vertical.TScrollbar",
            background="#334155",
            troughcolor="#0f172a",
            borderwidth=0,
            arrowcolor="#94a3b8",
        )

    @staticmethod
    def _bind_hover(widget: tk.Button, base_bg: str, hover_bg: str):
        widget.bind("<Enter>", lambda _e: widget.configure(bg=hover_bg))
        widget.bind("<Leave>", lambda _e: widget.configure(bg=base_bg))

    def _build_ui(self):
        self._configure_styles()

        # 1. Streamlined Top Header Bar
        self.hdr = tk.Frame(self, bg="#111726", pady=8, padx=12)
        self.hdr.pack(fill=tk.X)

        title_box = tk.Frame(self.hdr, bg="#111726")
        title_box.pack(side=tk.LEFT)
        tk.Label(title_box, text="⚡ AGENT HARNESS", font=("Segoe UI", 11, "bold"), fg="#38bdf8", bg="#111726").pack(side=tk.LEFT)

        tk.Label(title_box, text=" Target:", font=("Segoe UI", 8, "bold"), fg="#94a3b8", bg="#111726").pack(side=tk.LEFT, padx=(10, 4))
        self.engine_var = tk.StringVar(value=self.config_mgr.get_active_engine_id())
        profiles = self.config_mgr.get_all_engine_profiles()
        engine_choices = list(profiles.keys())
        self.engine_combo = ttk.Combobox(title_box, textvariable=self.engine_var, values=engine_choices, state="readonly", width=18)
        self.engine_combo.pack(side=tk.LEFT, padx=2)
        self.engine_combo.bind("<<ComboboxSelected>>", self._on_engine_selected)

        recheck_btn = tk.Button(
            title_box, text="🔄", font=("Segoe UI", 8, "bold"),
            bg="#1e293b", fg="#38bdf8", activebackground="#334155", activeforeground="#7dd3fc",
            relief=tk.FLAT, padx=6, pady=2, cursor="hand2", command=self._on_recheck_clicked,
        )
        recheck_btn.pack(side=tk.LEFT, padx=(4, 6))
        self._bind_hover(recheck_btn, "#1e293b", "#334155")

        self.status_pill = tk.Label(title_box, text="● SCANNING", font=("Segoe UI", 8, "bold"), fg="#f59e0b", bg="#1e293b", padx=8, pady=2)
        self.status_pill.pack(side=tk.LEFT, padx=2)

        self.editor_btn = tk.Button(
            title_box, text="🎮 EDITOR", font=("Segoe UI", 8, "bold"),
            bg="#10b981", fg="#ffffff", activebackground="#059669", activeforeground="#ffffff",
            relief=tk.FLAT, padx=10, pady=2, cursor="hand2", command=self._launch_editor,
        )
        self.editor_btn.pack(side=tk.LEFT, padx=(6, 4))
        self._bind_hover(self.editor_btn, "#10b981", "#059669")

        act_box = tk.Frame(self.hdr, bg="#111726")
        act_box.pack(side=tk.RIGHT)

        for label, bg_c, hover_c, cb in (
            ("🧙 Wizard", "#6d28d9", "#7c3aed", self._open_wizard_builder),
            ("🎓 Academy", "#047857", "#059669", self._open_academy),
            ("🔍 Scan", "#0369a1", "#0284c7", self._open_engine_scanner),
        ):
            b = tk.Button(act_box, text=label, font=("Segoe UI", 8, "bold"), bg=bg_c, fg="#ffffff",
                          relief=tk.FLAT, padx=8, pady=3, cursor="hand2", command=cb)
            b.pack(side=tk.LEFT, padx=2)
            self._bind_hover(b, bg_c, hover_c)

        tk.Frame(act_box, bg="#334155", width=1, height=20).pack(side=tk.LEFT, padx=6)

        dock_btn = tk.Button(act_box, text="📌 Dock", font=("Segoe UI", 8), bg="#1e293b", fg="#f1f5f9", relief=tk.FLAT, padx=8, pady=3, cursor="hand2", command=self._toggle_dock)
        dock_btn.pack(side=tk.LEFT, padx=2)
        self._bind_hover(dock_btn, "#1e293b", "#334155")

        self.upd_btn = tk.Button(act_box, text="🚀 Updates", font=("Segoe UI", 8, "bold"), bg="#334155", fg="#ffffff", relief=tk.FLAT, padx=8, pady=3, cursor="hand2", command=self._open_updater)
        self.upd_btn.pack(side=tk.LEFT, padx=2)

        set_btn = tk.Button(act_box, text="⚙️ Settings", font=("Segoe UI", 8), bg="#1e293b", fg="#f1f5f9", relief=tk.FLAT, padx=8, pady=3, cursor="hand2", command=self._open_settings)
        set_btn.pack(side=tk.LEFT, padx=2)
        self._bind_hover(set_btn, "#1e293b", "#334155")

        # 2. Main Two-Column Workspace
        self.paned = tk.PanedWindow(self, orient=tk.HORIZONTAL, bg="#0b0e14", sashwidth=5, sashrelief=tk.FLAT)
        self.paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)

        # Left Studio Sidebar (Organized into 3 clean tabs: Worlds | Palettes | QA & Props)
        self.palette_frame = tk.Frame(self.paned, bg="#0f172a", width=380)
        self.paned.add(self.palette_frame, minsize=340)

        self.studio_notebook = ttk.Notebook(self.palette_frame)
        self.studio_notebook.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self.worlds_tab = tk.Frame(self.studio_notebook, bg="#0f172a")
        self.palettes_tab = tk.Frame(self.studio_notebook, bg="#0f172a")
        self.studio_qa_tab = tk.Frame(self.studio_notebook, bg="#0f172a")

        self.studio_notebook.add(self.worlds_tab, text="🌍 Worlds")
        self.studio_notebook.add(self.palettes_tab, text="📐 Palettes")
        self.studio_notebook.add(self.studio_qa_tab, text="🛠️ QA & Props")

        self._build_primary_action_rail(self.worlds_tab)
        self._build_palette_ui(self.palettes_tab)
        self._build_qa_props_tab(self.studio_qa_tab)

        # Right: AI Architect Chat & Viewport Workspace
        self.chat_frame = tk.Frame(self.paned, bg="#0b0e14")
        self.paned.add(self.chat_frame, minsize=460)
        self._build_chat_ui(self.chat_frame)

        # 3. Bottom Status Bar
        self.status_bar = tk.Frame(self, bg="#111726", pady=4, padx=10)
        self.status_bar.pack(fill=tk.X)
        self.status_lbl = tk.Label(self.status_bar, text="Ready. Initialized Universal Multi-Engine Harness.", font=("Segoe UI", 8), fg="#94a3b8", bg="#111726")
        self.status_lbl.pack(side=tk.LEFT)
        self.engine_badge_lbl = tk.Label(self.status_bar, text="Engine: ut99_goty", font=("Segoe UI", 8, "bold"), fg="#38bdf8", bg="#111726")
        self.engine_badge_lbl.pack(side=tk.RIGHT)

    def _build_palette_ui(self, parent: tk.Frame):
        p_hdr = tk.Frame(parent, bg="#111c32", pady=6, padx=8)
        p_hdr.pack(fill=tk.X)
        tk.Label(p_hdr, text="ENGINE BLUEPRINT PALETTES", font=("Segoe UI", 8, "bold"), fg="#38bdf8", bg="#111c32").pack(anchor=tk.W)

        self.palette_notebook = ttk.Notebook(parent)
        self.palette_notebook.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self.tab_map = {
            "ut99_goty": 0,
            "ut99_chaosut": 0,
            "ut99_tacticalops": 0,
            "ut99_utron": 1,
            "ut2004": 2,
            "ut2003": 2,
            "ut2004_utron2004": 2,
        }

        tab_goty = tk.Frame(self.palette_notebook, bg="#0f172a")
        self.palette_notebook.add(tab_goty, text="🏆 UT99 Base")
        self._populate_palette_tab(tab_goty, get_ut99_goty_palette(self._send_prompt))

        tab_utron = tk.Frame(self.palette_notebook, bg="#0f172a")
        self.palette_notebook.add(tab_utron, text="⚡ UTron (TC)")
        self._populate_palette_tab(tab_utron, get_ut99_utron_palette(self._send_prompt))

        tab_ut2004 = tk.Frame(self.palette_notebook, bg="#0f172a")
        self.palette_notebook.add(tab_ut2004, text="⚔️ UT2004")
        self._populate_palette_tab(tab_ut2004, get_ut2004_palette(self._send_prompt))

    def _build_primary_action_rail(self, parent: tk.Frame):
        """Builds the clean Worlds & Skybox Test Image studio tab."""
        # Card 1: Premier FormulaEngine v4 Worlds
        world_card = tk.Frame(parent, bg="#111c32", padx=8, pady=8, highlightbackground="#1e293b", highlightthickness=1)
        world_card.pack(fill=tk.X, padx=6, pady=(8, 6))
        tk.Label(world_card, text="PREMIER WORLDS (FORMULAV4 3D PRINTER)", font=("Segoe UI", 8, "bold"), fg="#38bdf8", bg="#111c32").pack(anchor=tk.W, pady=(0, 6))

        self.world_build_buttons = {}
        world_specs = [
            ("valley", "🏔️ THE VALLEY (VALLEY FORTRESS)", "#15803d", "#166534", "Fractal ridge • Stepped stairs • River WaterZone • Lift & Sentinel"),
            ("moonbase", "🌕 MOONBASE (ORBITAL CRATER)", "#1d4ed8", "#1e40af", "Lunar dunes • Airlock Mover • Cargo Lift • Radar & Console"),
            ("desert", "🏜️ DESERT (OASIS CANYON RUINS)", "#b45309", "#92400e", "Sand dunes • Temple stairs • Oasis WaterZone • Obelisk & Urns"),
        ]
        for world_key, label, bg_color, hover_col, caption in world_specs:
            row = tk.Frame(world_card, bg="#0b1324", padx=6, pady=5)
            row.pack(fill=tk.X, pady=3)
            btn = tk.Button(
                row, text=label, font=("Segoe UI", 8, "bold"),
                bg=bg_color, fg="#ffffff", activebackground=hover_col, activeforeground="#ffffff",
                relief=tk.FLAT, padx=8, pady=5, anchor=tk.W, cursor="hand2",
                command=lambda k=world_key: self._build_test_image_world(k),
            )
            btn.pack(fill=tk.X)
            self._bind_hover(btn, bg_color, hover_col)
            self.world_build_buttons[world_key] = btn
            tk.Label(row, text=caption, font=("Segoe UI", 7), fg="#94a3b8", bg="#0b1324", anchor=tk.W).pack(fill=tk.X, pady=(2, 0))

        # Card 2: 5-Environment Skybox Showcase Grid
        sky_card = tk.Frame(parent, bg="#111c32", padx=8, pady=8, highlightbackground="#1e293b", highlightthickness=1)
        sky_card.pack(fill=tk.X, padx=6, pady=6)
        tk.Label(sky_card, text="SKYBOX SHOWCASES (5 ENVIRONMENTS)", font=("Segoe UI", 8, "bold"), fg="#a78bfa", bg="#111c32").pack(anchor=tk.W, pady=(0, 6))

        self.skybox_build_buttons = {}
        sky_specs = [
            ("day", "☀️ DAY", "#0284c7", "#0369a1"),
            ("night", "🌙 NIGHT", "#312e81", "#3730a3"),
            ("space", "🌌 SPACE", "#0f766e", "#115e59"),
            ("alien", "👽 ALIEN", "#7e22ce", "#6b21a8"),
            ("hellfire", "🔥 HELLFIRE", "#b91c1c", "#991b1b"),
        ]
        row1 = tk.Frame(sky_card, bg="#111c32")
        row1.pack(fill=tk.X, pady=(0, 4))
        row2 = tk.Frame(sky_card, bg="#111c32")
        row2.pack(fill=tk.X)
        for idx, (s_key, s_label, s_bg, s_hover) in enumerate(sky_specs):
            target_row = row1 if idx < 3 else row2
            sbtn = tk.Button(
                target_row, text=s_label, font=("Segoe UI", 8, "bold"),
                bg=s_bg, fg="#ffffff", activebackground=s_hover, activeforeground="#ffffff",
                relief=tk.FLAT, padx=6, pady=5, cursor="hand2",
                command=lambda k=s_key: self._build_skybox_showcase(k),
            )
            sbtn.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
            self._bind_hover(sbtn, s_bg, s_hover)
            self.skybox_build_buttons[s_key] = sbtn

        # Card 3: Quick Build Actions
        ops_card = tk.Frame(parent, bg="#111c32", padx=8, pady=8, highlightbackground="#1e293b", highlightthickness=1)
        ops_card.pack(fill=tk.X, padx=6, pady=6)
        tk.Label(ops_card, text="DIRECT EDITOR COMPILATION", font=("Segoe UI", 8, "bold"), fg="#34d399", bg="#111c32").pack(anchor=tk.W, pady=(0, 6))
        ops_row = tk.Frame(ops_card, bg="#111c32")
        ops_row.pack(fill=tk.X)
        b_reb = tk.Button(ops_row, text="🔄 FULL REBUILD", font=("Segoe UI", 8, "bold"), bg="#0284c7", fg="#ffffff", relief=tk.FLAT, pady=5, cursor="hand2", command=self._quick_rebuild)
        b_reb.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 3))
        self._bind_hover(b_reb, "#0284c7", "#0369a1")
        b_vp = tk.Button(ops_row, text="📐 4-VIEW SETUP", font=("Segoe UI", 8, "bold"), bg="#1e293b", fg="#38bdf8", relief=tk.FLAT, pady=5, cursor="hand2", command=self._quick_configure_viewports)
        b_vp.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(3, 0))
        self._bind_hover(b_vp, "#1e293b", "#334155")

    def _build_qa_props_tab(self, parent: tk.Frame):
        """Builds the organized QA, Art-Director, Checkpoints, and Sculta Hero Props tab."""
        qa_card = tk.Frame(parent, bg="#111c32", padx=8, pady=8, highlightbackground="#1e293b", highlightthickness=1)
        qa_card.pack(fill=tk.X, padx=6, pady=(8, 6))
        tk.Label(qa_card, text="LAYER A QA, ART DIRECTOR & CHECKPOINTS", font=("Segoe UI", 8, "bold"), fg="#38bdf8", bg="#111c32").pack(anchor=tk.W, pady=(0, 6))

        grid_r1 = tk.Frame(qa_card, bg="#111c32")
        grid_r1.pack(fill=tk.X, pady=(0, 4))
        grid_r2 = tk.Frame(qa_card, bg="#111c32")
        grid_r2.pack(fill=tk.X, pady=(0, 4))
        grid_r3 = tk.Frame(qa_card, bg="#111c32")
        grid_r3.pack(fill=tk.X)

        for target_r, q_text, q_bg, q_hv, q_cmd in (
            (grid_r1, "✅ Layer A Lint", "#047857", "#065f46", self._on_quick_lint_map),
            (grid_r1, "🎨 Art-Direct Loop", "#be185d", "#9d174d", self._on_quick_art_direct),
            (grid_r2, "🧭 4-View T3D", "#6d28d9", "#5b21b6", self._on_quick_render_t3d_preview),
            (grid_r2, "💾 Checkpoint", "#1d4ed8", "#1e40af", self._on_quick_checkpoint),
            (grid_r3, "↩️ Undo Last TX", "#334155", "#475569", self._on_quick_undo),
        ):
            qb = tk.Button(
                target_r, text=q_text, font=("Segoe UI", 8, "bold"),
                bg=q_bg, fg="#ffffff", relief=tk.FLAT, padx=6, pady=5, cursor="hand2", command=q_cmd,
            )
            qb.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
            self._bind_hover(qb, q_bg, q_hv)

        # Card 2: Sculta Hero Prop Pipeline (.3d + .t3d)
        prop_card = tk.Frame(parent, bg="#111c32", padx=8, pady=8, highlightbackground="#1e293b", highlightthickness=1)
        prop_card.pack(fill=tk.X, padx=6, pady=6)
        tk.Label(prop_card, text="SCULTA HERO PROPS (.3D VERTEX MESH + .T3D)", font=("Segoe UI", 8, "bold"), fg="#fbbf24", bg="#111c32").pack(anchor=tk.W, pady=(0, 4))

        from core.sculta_sidecar import SCULTA_HERO_PROP_RECIPES, ScultaSidecar
        det = ScultaSidecar.detect()
        mode_lbl = f"Mode: {det.get('mode', 'procedural_mit')} | npx={'YES' if det.get('npx_available') else 'NO'}"
        self.sculta_mode_lbl = tk.Label(prop_card, text=mode_lbl, font=("Segoe UI", 7), fg="#94a3b8", bg="#111c32", anchor=tk.W)
        self.sculta_mode_lbl.pack(fill=tk.X, pady=(0, 6))

        self.prop_recipe_var = tk.StringVar(value="fortress_statue")
        self.prop_recipe_combo = ttk.Combobox(
            prop_card,
            textvariable=self.prop_recipe_var,
            values=list(SCULTA_HERO_PROP_RECIPES.keys()),
            state="readonly",
        )
        self.prop_recipe_combo.pack(fill=tk.X, pady=(0, 6))

        synth_btn = tk.Button(
            prop_card,
            text="🗿 SYNTHESIZE HERO PROP (.3D + .T3D)",
            font=("Segoe UI", 8, "bold"),
            bg="#b45309",
            fg="#ffffff",
            relief=tk.FLAT,
            pady=5,
            cursor="hand2",
            command=self._on_synthesize_sculta_prop,
        )
        synth_btn.pack(fill=tk.X)
        self._bind_hover(synth_btn, "#b45309", "#92400e")

    def _build_skybox_showcase(self, preset_key: str):
        """Triggers a 1-click 3D-Printer build for one of the 5 UT99 Skybox Showcase environments."""
        from core.formula_engine import FormulaEngine
        titles = {
            "day": "☀️ Skybox Showcase: Radiant Alpine Day",
            "night": "🌙 Skybox Showcase: Midnight Crescent Moon & Stars",
            "space": "🌌 Skybox Showcase: Deep Space Nebula & Orbiting Planet",
            "alien": "👽 Skybox Showcase: Alien Bio-Nebula Horizon",
            "hellfire": "🔥 Skybox Showcase: Volcanic Hellfire Inferno",
        }
        cmds = FormulaEngine.generate_ut99_skybox_environment(
            preset=preset_key,
            system_dir=self.controller.system_dir,
        )
        self._execute_direct_blueprint(titles.get(preset_key, f"Skybox Showcase ({preset_key})"), cmds)

    def _build_test_image_world(self, world_key: str):
        """Triggers a 1-click 3D-Printer build for The Valley, Moonbase, or Desert."""
        from core.formula_engine import FormulaEngine

        sys_dir = getattr(self.controller, "system_dir", None)
        if world_key == "valley":
            title = "The Valley (Valley Fortress)"
            cmds = FormulaEngine.generate_ut99_valley_fortress(system_dir=sys_dir, detail_level="ultra")
        elif world_key == "moonbase":
            title = "Moonbase (Moonbase Crater)"
            cmds = FormulaEngine.generate_ut99_moonbase_crater(system_dir=sys_dir)
        elif world_key == "desert":
            title = "Desert (Desert Ruins)"
            cmds = FormulaEngine.generate_ut99_desert_ruins(system_dir=sys_dir)
        else:
            self._append_chat("AI Architect", f"⚠️ Unknown world test image key: `{world_key}`")
            return

        self._execute_direct_blueprint(title, cmds)

    def _populate_palette_tab(self, parent: tk.Frame, palette_data: List[Dict[str, Any]]):
        canvas = tk.Canvas(parent, bg="#0f172a", highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=canvas.yview)
        scroll_content = tk.Frame(canvas, bg="#0f172a")

        scroll_content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=scroll_content, anchor="nw")
        canvas.bind("<Configure>", lambda e, w=win_id: canvas.itemconfigure(w, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)

        def _on_wheel(ev):
            canvas.yview_scroll(int(-1 * (ev.delta / 120)), "units")
        canvas.bind("<Enter>", lambda _e: canvas.bind_all("<MouseWheel>", _on_wheel))
        canvas.bind("<Leave>", lambda _e: canvas.unbind_all("<MouseWheel>"))

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        for cat in palette_data:
            cat_hdr = tk.Label(scroll_content, text=cat["category"], font=("Segoe UI", 8, "bold"), fg="#38bdf8", bg="#111c32", pady=5, padx=8, anchor=tk.W)
            cat_hdr.pack(fill=tk.X, pady=(8, 2), padx=2)

            for itm in cat.get("items", []):
                btn_f = tk.Frame(scroll_content, bg="#1e293b", padx=7, pady=5)
                btn_f.pack(fill=tk.X, pady=2, padx=4)

                title_text = itm.get("title") or itm.get("name") or "Action"
                prompt_text = itm.get("prompt")
                action_cb = itm.get("action")
                cmds_factory = itm.get("commands_factory")
                direct_cmds = itm.get("commands")

                if cmds_factory:
                    def _make_cmd(t=title_text, cf=cmds_factory):
                        def _handler():
                            try:
                                cmds = cf()
                                self._execute_direct_blueprint(t, cmds)
                            except Exception as ex:
                                logger.error(f"Error evaluating blueprint factory for '{t}': {ex}")
                                self._append_chat("AI Architect", f"⚠️ Error building blueprint **{t}**: {str(ex)}")
                        return _handler
                    cmd = _make_cmd()
                elif direct_cmds:
                    cmd = lambda t=title_text, c=direct_cmds: self._execute_direct_blueprint(t, c)
                elif action_cb:
                    cmd = action_cb
                elif prompt_text:
                    cmd = lambda p=prompt_text: self._send_prompt(p)
                else:
                    cmd = lambda: None

                btn = tk.Button(
                    btn_f,
                    text=title_text,
                    font=("Segoe UI", 8, "bold"),
                    fg="#7dd3fc",
                    bg="#0f172a",
                    activebackground="#1e293b",
                    activeforeground="#ffffff",
                    relief=tk.FLAT,
                    anchor=tk.W,
                    padx=6,
                    pady=3,
                    cursor="hand2",
                    command=cmd,
                )
                btn.pack(fill=tk.X)
                self._bind_hover(btn, "#0f172a", "#172554")

                desc_text = itm.get("desc", "")
                if desc_text:
                    desc = tk.Label(btn_f, text=desc_text, font=("Segoe UI", 7), fg="#94a3b8", bg="#1e293b", justify=tk.LEFT, wraplength=310)
                    desc.pack(anchor=tk.W, pady=(3, 0))

    def _execute_direct_blueprint(self, title: str, commands: Optional[List[str]]):
        """Executes a procedural blueprint directly into UnrealEd in real-time."""
        if not commands:
            logger.warning(f"No commands provided for blueprint: {title}")
            self._append_chat("Quick Palette", f"⚠️ No commands generated for **{title}**.")
            return

        self._append_chat("Quick Palette", f"🚀 Executing **{title}** ({len(commands)} commands)...")
        self._set_status(f"Building {title}...")

        def _stage(stage: str, index: int, total: int, command: str):
            self._set_status(f"{title}: {stage} ({index}/{total})")

        def _worker():
            try:
                if not self.controller.is_connected():
                    logger.info("UnrealEd not currently connected; attempting window discovery or auto-launch...")
                    hwnd_main, _, _ = self.controller.find_unrealed_window()
                    if not hwnd_main:
                        self._append_chat("AI Architect", "⚠️ UnrealEd is not open. Auto-launching editor for active engine profile...")
                        launched = self.controller.launch_editor()
                        if launched:
                            for _ in range(12):
                                time.sleep(1.0)
                                if self.controller.is_connected():
                                    self._append_chat("AI Architect", "🔗 UnrealEd connected!")
                                    break

                report = self.controller.execute_batch_staged(commands, stage_callback=_stage)
                success_count = sum(1 for r in report.get("results", []) if r.get("success", True))
                heal = report.get("self_heal") or {}
                heal_note = ""
                if heal:
                    heal_note = (
                        f"\n🖨️ 3D-Printer QA: **{'PASS' if heal.get('ok') else 'NEEDS REVIEW'}** "
                        f"({heal.get('attempts', 1)} pass(es))"
                    )
                if report.get("ok"):
                    self._append_chat(
                        "AI Architect",
                        f"✅ **{title} Built Successfully!**\nExecuted {success_count} 3D-Printer stages/commands in UnrealEd.{heal_note}",
                    )
                else:
                    last_err = ""
                    for r in reversed(report.get("results", [])):
                        if not r.get("success"):
                            last_err = r.get("error", "")
                            break
                    err_hint = f"\n*Details: {last_err}*" if last_err else ""
                    self._append_chat("AI Architect", f"⚠️ **{title} stopped during {report.get('stage', 'build')}.**\nExecuted {success_count}/{len(commands)} commands.{err_hint}{heal_note}")
                try:
                    self.llm_engine.memory_engine.record_build_event(
                        engine_id=self.config_mgr.get_active_engine_id(),
                        build_type=f"World Builder Button: {title}",
                        command_count=len(commands),
                        status="success" if report.get("ok") else "partial",
                        details=heal_note.strip() or "Direct blueprint 3D-Printer execution",
                    )
                except Exception as mem_exc:
                    logger.debug(f"Telemetry record skipped: {mem_exc}")
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Direct blueprint build error: {e}")
                self._append_chat("AI Architect", f"⚠️ Error: {str(e)}")
                self._set_status("Build Error.")

        threading.Thread(target=_worker, daemon=True).start()

    def _build_chat_ui(self, parent: tk.Frame):
        # Compact Workspace Toolbar
        chat_hdr = tk.Frame(parent, bg="#111726", padx=10, pady=5)
        chat_hdr.pack(fill=tk.X, padx=4, pady=(4, 0))
        tk.Label(chat_hdr, text="💬 AI ARCHITECT WORKSPACE", font=("Segoe UI", 8, "bold"), fg="#38bdf8", bg="#111726").pack(side=tk.LEFT)
        clr_btn = tk.Button(chat_hdr, text="🗑️ Clear", font=("Segoe UI", 7, "bold"), bg="#1e293b", fg="#94a3b8", relief=tk.FLAT, padx=7, pady=2, cursor="hand2", command=self._clear_chat)
        clr_btn.pack(side=tk.RIGHT, padx=(4, 0))
        self._bind_hover(clr_btn, "#1e293b", "#334155")
        snap_btn = tk.Button(chat_hdr, text="📸 Grab Viewport", font=("Segoe UI", 7, "bold"), bg="#1e293b", fg="#7dd3fc", relief=tk.FLAT, padx=7, pady=2, cursor="hand2", command=self._attach_viewport)
        snap_btn.pack(side=tk.RIGHT)
        self._bind_hover(snap_btn, "#1e293b", "#334155")

        # Chat Display Box + Paired Scrollbar
        chat_wrap = tk.Frame(parent, bg="#0f172a")
        chat_wrap.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)

        self.chat_display = tk.Text(
            chat_wrap,
            bg="#0f172a",
            fg="#e2e8f0",
            font=("Segoe UI", 10),
            wrap=tk.WORD,
            padx=14,
            pady=12,
            borderwidth=0,
            highlightthickness=0,
            state=tk.DISABLED,
        )
        chat_scroll = ttk.Scrollbar(chat_wrap, orient=tk.VERTICAL, command=self.chat_display.yview)
        self.chat_display.configure(yscrollcommand=chat_scroll.set)
        self.chat_display.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        chat_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.chat_display.tag_config("sender_tag", foreground="#38bdf8", font=("Segoe UI", 9, "bold"))
        self.chat_display.tag_config("user_tag", foreground="#34d399", font=("Segoe UI", 9, "bold"))
        self.chat_display.tag_config("qa_tag", foreground="#f472b6", font=("Segoe UI", 9, "bold"))
        self.chat_display.tag_config("sys_tag", foreground="#a78bfa", font=("Segoe UI", 9, "bold"))

        # Quick Direct Actions Bar
        self.quick_bar = tk.Frame(parent, bg="#0b1324", padx=4, pady=3)
        self.quick_bar.pack(fill=tk.X, padx=4, pady=(0, 2))
        for text, cmd_text, bg_col in [
            ("📐 VIEWPORTS", "VIEWPORTS", "#1e293b"),
            ("🔨 BSP REBUILD", "MAP REBUILD", "#1e293b"),
            ("💡 LIGHT APPLY", "LIGHT APPLY", "#1e293b"),
            ("🧭 BUILD PATHS", "PATHS DEFINE", "#1e293b"),
            ("🔍 MAP CHECK", "MAP CHECK", "#1e293b"),
            ("▶ PLAYTEST", "PLAYTEST", "#065f46"),
        ]:
            if cmd_text == "VIEWPORTS":
                cb = self._quick_configure_viewports
            elif cmd_text == "PLAYTEST":
                cb = self._launch_playtest
            else:
                cb = lambda c=cmd_text: self._execute_direct_command(c)
            qb = tk.Button(
                self.quick_bar,
                text=text,
                font=("Segoe UI", 7, "bold"),
                bg=bg_col,
                fg="#7dd3fc" if bg_col == "#1e293b" else "#34d399",
                activebackground="#334155",
                activeforeground="#ffffff",
                relief=tk.FLAT,
                padx=5,
                pady=3,
                cursor="hand2",
                command=cb,
            )
            qb.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        # Bottom Input & Staging Area
        self.artifact_frame = tk.Frame(parent, bg="#111726", padx=6, pady=4)
        self.artifact_frame.pack(fill=tk.X, padx=4, pady=(2, 0))
        tk.Button(self.artifact_frame, text="📎 FILE", font=("Segoe UI", 7, "bold"), bg="#1e293b", fg="#f8fafc", relief=tk.FLAT, padx=7, pady=2, cursor="hand2", command=self._attach_file).pack(side=tk.LEFT, padx=2)
        tk.Button(self.artifact_frame, text="🖼 IMAGE", font=("Segoe UI", 7, "bold"), bg="#1e293b", fg="#f8fafc", relief=tk.FLAT, padx=7, pady=2, cursor="hand2", command=self._attach_image).pack(side=tk.LEFT, padx=2)
        tk.Button(self.artifact_frame, text="CLEAR", font=("Segoe UI", 7), bg="#334155", fg="#f8fafc", relief=tk.FLAT, padx=7, pady=2, cursor="hand2", command=self._clear_artifacts).pack(side=tk.RIGHT, padx=2)
        self.artifact_status = tk.Label(self.artifact_frame, text="No artifacts", font=("Segoe UI", 7), fg="#64748b", bg="#111726")
        self.artifact_status.pack(side=tk.LEFT, padx=8)

        in_frame = tk.Frame(parent, bg="#111726", pady=6, padx=6)
        in_frame.pack(fill=tk.X, padx=4, pady=(0, 4))

        self.input_entry = tk.Entry(in_frame, font=("Segoe UI", 10), bg="#0f172a", fg="#f8fafc", insertbackground="#38bdf8", relief=tk.FLAT)
        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6), ipady=7)
        self.input_entry.bind("<Return>", lambda e: self._on_submit_input())

        self.send_btn = tk.Button(
            in_frame,
            text="SEND ▶",
            font=("Segoe UI", 9, "bold"),
            bg="#0284c7",
            fg="#ffffff",
            relief=tk.FLAT,
            padx=16,
            pady=6,
            cursor="hand2",
            command=self._on_submit_input,
        )
        self.send_btn.pack(side=tk.RIGHT)
        self._bind_hover(self.send_btn, "#0284c7", "#0369a1")

        # Initial Welcome Message
        active_engine = self.config_mgr.get_active_engine_profile()
        self._append_chat(
            "AI Architect",
            f"⚡ **Universal Standalone Agent Harness Online.**\nActive Target: **{active_engine.get('name')}**.\nAsk me to construct rooms, arenas, spawn UTron diffusers/wirenodes, or click any blueprint from the palette!",
        )
        if not HAS_PYWIN32:
            self._append_chat(
                "System Warning",
                "⚠️ **WARNING: pywin32 is NOT available in this Python runtime.**\n"
                "UnrealEd window detection and command injection are disabled.\n"
                "Please run using the project virtualenv: `.venv\\Scripts\\python.exe` or install pywin32.",
            )

    def _register_artifact(self, path: str, kind: str):
        artifact_path = Path(path)
        try:
            size = artifact_path.stat().st_size
            if size > 8 * 1024 * 1024:
                messagebox.showwarning("Artifact too large", "Please select a file smaller than 8 MB.", parent=self)
                return
            digest = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
            artifact = {"path": str(artifact_path.resolve()), "name": artifact_path.name,
                        "kind": kind, "size": size, "sha256": digest}
            self.chat_artifacts.append(artifact)
            try:
                self.llm_engine.memory_engine.record_artifact(
                    artifact_id=digest, path=artifact["path"], kind=kind,
                    size=size, sha256=digest,
                )
            except Exception as exc:
                logger.warning(f"Artifact memory record failed: {exc}")
            self.artifact_status.configure(text=f"{len(self.chat_artifacts)} artifact(s) staged")
            self._append_chat("Artifact", f"Attached `{artifact_path.name}` ({kind}, {size} bytes, SHA-256 `{digest[:12]}…`).")
        except OSError as exc:
            messagebox.showerror("Artifact error", str(exc), parent=self)

    def _attach_file(self):
        path = filedialog.askopenfilename(parent=self, title="Attach document or Unreal artifact",
                                          filetypes=[("Supported files", "*.md *.txt *.json *.t3d *.log *.uc"), ("All files", "*.*")])
        if path:
            self._register_artifact(path, "document")

    def _attach_image(self):
        path = filedialog.askopenfilename(parent=self, title="Attach reference image",
                                          filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp"), ("All files", "*.*")])
        if path:
            self._register_artifact(path, "image")

    def _attach_viewport(self):
        image_bytes = self.controller.capture_viewport_image()
        if not image_bytes:
            messagebox.showwarning("Viewport unavailable", "No connected UnrealEd viewport could be captured.", parent=self)
            return
        target = Path(__file__).resolve().parent.parent / "logs" / "screenshots" / f"chat_viewport_{int(time.time())}.png"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(image_bytes)
        self._register_artifact(str(target), "viewport")

    def _clear_artifacts(self):
        self.chat_artifacts.clear()
        self.artifact_status.configure(text="No artifacts")

    def _set_status(self, text: str):
        """Thread-safe status label updater."""
        if threading.current_thread() is threading.main_thread():
            self.status_lbl.configure(text=text)
        else:
            self.after(0, lambda: self.status_lbl.configure(text=text))

    def _append_chat(self, sender: str, text: str):
        """Thread-safe chat appending with semantic sender tags."""
        tag = "sender_tag"
        s_low = sender.lower()
        if "kirk" in s_low:
            tag = "user_tag"
        elif any(k in s_low for k in ("qa", "art", "tx", "sculta", "t3d")):
            tag = "qa_tag"
        elif "system" in s_low:
            tag = "sys_tag"

        def _do_append():
            self.chat_display.configure(state=tk.NORMAL)
            self.chat_display.insert(tk.END, f"\n[{sender}]\n", tag)
            self.chat_display.insert(tk.END, f"{text}\n")
            self.chat_display.see(tk.END)
            self.chat_display.configure(state=tk.DISABLED)

        if threading.current_thread() is threading.main_thread():
            _do_append()
        else:
            self.after(0, _do_append)

    def _clear_chat(self):
        """Clears chat display and conversation history safely."""
        self.chat_history.clear()
        self.chat_display.configure(state=tk.NORMAL)
        self.chat_display.delete("1.0", tk.END)
        self.chat_display.configure(state=tk.DISABLED)
        self._set_status("Chat cleared.")

    def _on_submit_input(self):
        msg = self.input_entry.get().strip()
        if not msg:
            return
        self.input_entry.delete(0, tk.END)
        self._send_prompt(msg)

    def _send_prompt(self, prompt: str):
        self._append_chat("Kirk LaSalle", prompt)
        self.chat_history.append({"role": "user", "content": prompt})

        # Run inference in worker thread to prevent UI freezing
        threading.Thread(target=self._worker_inference, args=(prompt,), daemon=True).start()

    def _worker_inference(self, prompt: str):
        try:
            self._set_status("Agent thinking and executing tools...")
            resp = self.llm_engine.chat(prompt, self.chat_history, artifacts=self.chat_artifacts)
            content = resp.get("content", "")
            tool_execs = resp.get("tool_executions", [])

            tool_summary = ""
            if tool_execs:
                tool_summary = f"\n\n🛠️ **Executed {len(tool_execs)} UnrealEd Tools:**\n"
                for t in tool_execs:
                    tool_summary += f" • `{t.get('tool')}` -> {t.get('result', {}).get('status', 'done')}\n"

            final_text = content + tool_summary
            self.chat_history.append({"role": "assistant", "content": final_text})
            self._append_chat("AI Architect", final_text)
            self._set_status("Ready.")
            self.chat_artifacts.clear()
            self.after(0, lambda: self.artifact_status.configure(text="No artifacts"))

        except Exception as e:
            logger.error(f"Inference worker error: {e}")
            self._append_chat("AI Architect", f"⚠️ Error: {str(e)}")
            self._set_status("Ready.")
    def _select_palette_tab_for_engine(self, engine_id: str):
        """Switches the active tab in the Quick Architect Palette notebook to match the engine."""
        idx = getattr(self, "tab_map", {}).get(engine_id, 0)
        try:
            self.palette_notebook.select(idx)
        except Exception:
            pass

    def _switch_and_initialize_engine(
        self,
        engine_id: str,
        force_recheck: bool = False,
        is_startup: bool = False,
    ):
        """
        Performs one-time or on-demand checking and persistent initialization for the selected engine.
        Updates controller paths, refreshes LLM context, switches palette notebook tab, and updates UI status.
        """
        logger.info(f"Target Engine Switching to: '{engine_id}' (force_recheck={force_recheck}, is_startup={is_startup})")

        # 1. Update config & persistent verification state
        self.config_mgr.set_active_engine_id(engine_id)
        status = self.config_mgr.verify_and_initialize_engine(engine_id, force_recheck=force_recheck)

        # 2. Refresh controller and LLM engine context
        self.controller._refresh_paths()
        self.llm_engine._refresh_context()

        # 3. Switch Palette tab to match engine
        self._select_palette_tab_for_engine(engine_id)

        # 4. Check connection and update status UI
        prof = self.config_mgr.get_active_engine_profile()
        is_conn = self.controller.is_connected()
        if is_conn:
            self.status_pill.configure(text="● ONLINE", fg="#22c55e", bg="#14532d")
        elif not status.get("verified", False):
            self.status_pill.configure(text="⚠️ PATH CHECK", fg="#f59e0b", bg="#451a03")
        else:
            self.status_pill.configure(text="● OFFLINE", fg="#ef4444", bg="#450a0a")

        summary_str = status.get("summary", "Initialized")
        self.status_lbl.configure(text=f"Target: {prof.get('name')} | {summary_str}")
        if hasattr(self, "engine_badge_lbl"):
            self.engine_badge_lbl.configure(text=f"Engine: {engine_id} ({prof.get('generation', 'UE1')})")

        # 5. Output chat notification
        gen = prof.get("generation", "UE1")
        cat = prof.get("category", "Base Engine")
        mods_status = status.get("supported_mods") or self.config_mgr.check_supported_mods_status(engine_id)
        installed_mods = [
            f"{m['name'].split(':', 1)[0]} ({m['state']})"
            for m in mods_status.values()
            if m.get("installed") or m.get("active")
        ]
        ini_audit = status.get("ini_audit") or {}
        preflight_lines: List[str] = []
        if installed_mods:
            preflight_lines.append(f"🧩 Supported Mods Check: {', '.join(installed_mods)}")
        isolated = ini_audit.get("isolated_mod_packages") or []
        missing = ini_audit.get("missing_packages") or []
        if ini_audit.get("modified") and (isolated or missing or ini_audit.get("paths_reordered")):
            ini_name = Path(ini_audit.get("ini_file", "INI")).name
            actions = []
            if isolated or missing:
                actions.append(f"isolated {', '.join(isolated + missing)}")
            if ini_audit.get("paths_reordered"):
                actions.append("ordered *.u Paths before *.utx")
            preflight_lines.append(f"🛡️ INI Preflight ({ini_name}): {'; '.join(actions)}")
        preflight_block = ("\n" + "\n".join(preflight_lines)) if preflight_lines else ""

        if is_startup:
            self._append_chat(
                "System",
                f"⚡ **Initialized Target Engine**: **{prof.get('name')}** ({gen} / {cat})\n"
                f"📁 System Dir: `{self.controller.system_dir}`\n"
                f"🔍 Status: {summary_str}{preflight_block}\n"
                f"💡 To switch engines or mods, select the **Target** dropdown above and click **🔄 RE-CHECK** anytime.",
            )
        else:
            recheck_tag = " (Forced Re-Check)" if force_recheck else ""
            self._append_chat(
                "System",
                f"🔄 **Target Engine Switched{recheck_tag}**: **{prof.get('name')}** ({gen})\n"
                f"📁 System Dir: `{self.controller.system_dir}`\n"
                f"🔍 Status: {summary_str}{preflight_block}\n"
                f"⚡ Quick Architect Palette automatically switched to **{prof.get('name')}**.",
            )

    def _on_engine_selected(self, event=None):
        selected_id = self.engine_var.get()
        self._switch_and_initialize_engine(selected_id, force_recheck=False, is_startup=False)

    def _on_recheck_clicked(self):
        selected_id = self.engine_var.get()
        self._switch_and_initialize_engine(selected_id, force_recheck=True, is_startup=False)


    def _toggle_dock(self):
        if not HAS_PYWIN32:
            messagebox.showinfo("Docking", "pywin32 is required for in-editor docking.")
            return

        hwnd_main, _, _ = self.controller.find_unrealed_window()
        if not hwnd_main:
            messagebox.showwarning("Docking", "UnrealEd window not found to dock against.")
            return

        my_hwnd = int(self.frame(), 16) if isinstance(self.frame(), str) else self.winfo_id()

        try:
            ed_rect = win32gui.GetWindowRect(hwnd_main)
            ed_x, ed_y, ed_w, ed_h = ed_rect[0], ed_rect[1], ed_rect[2] - ed_rect[0], ed_rect[3] - ed_rect[1]

            dock_width = 460
            win32gui.SetWindowPos(hwnd_main, win32con.HWND_TOP, ed_x, ed_y, max(ed_w - dock_width, 600), ed_h, win32con.SWP_SHOWWINDOW)
            win32gui.SetWindowPos(my_hwnd, win32con.HWND_TOP, ed_x + max(ed_w - dock_width, 600), ed_y, dock_width, ed_h, win32con.SWP_SHOWWINDOW)
            self.status_lbl.configure(text="Docked alongside UnrealEd.")
        except Exception as e:
            logger.error(f"Docking error: {e}")

    def _launch_editor(self):
        """Triggers the launch of UnrealEd for the currently active engine profile."""
        self.status_lbl.configure(text="Launching UnrealEd for active profile...")
        success = self.controller.launch_editor()
        if success:
            self.status_lbl.configure(text="UnrealEd launched. Connecting...")
        else:
            self.status_lbl.configure(text="Failed to launch UnrealEd. Check paths in Settings.")

    def _quick_rebuild(self):
        """Executes full CSG BSP rebuild, lighting calculation, path definition, and viewport redraw."""
        self._append_chat("Quick Action", "🔄 **Rebuilding Geometry, Lighting & AI Paths in UnrealEd...**")
        self._set_status("Rebuilding Map...")

        def _worker():
            try:
                active_engine = self.config_mgr.get_active_engine_id()
                path_cmd = "PATHS DEFINE" if active_engine in ["ut2003", "ut2004"] else "PATHS BUILD"
                cmds = ["MAP REBUILD", "LIGHT APPLY", path_cmd, "VIEWPORT REDRAW", "FLUSH"]
                results = self.controller.execute_batch(cmds)
                success_count = sum(1 for r in results if r.get("success", True))
                gate = self.controller.validate_editor_log()
                if success_count == len(cmds) and gate.get("ok", True):
                    self._append_chat("AI Architect", f"✅ **Full Map Rebuild Complete!** Geometry, lighting, and path network updated (`{path_cmd}`).")
                else:
                    self._append_chat("AI Architect", f"⚠️ Rebuild executed ({success_count}/{len(cmds)} commands succeeded, {gate.get('error_count', 0)} log warnings).")
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Quick rebuild error: {e}")
                self._append_chat("AI Architect", f"⚠️ Rebuild error: {e}")
                self._set_status("Rebuild Error.")

        threading.Thread(target=_worker, daemon=True).start()

    def _quick_configure_viewports(self):
        """Configures the standard 4-viewport layout (Top, Front, Side + Dynamic Light)."""
        self._append_chat("Quick Action", "📐 **Configuring Standard 4-Viewport Layout (Top, Front, Side + Dynamic Light)...**")
        self._set_status("Configuring Viewports...")

        def _worker():
            try:
                res = self.controller.configure_standard_viewports()
                if res.get("success"):
                    self._append_chat("AI Architect", "✅ **Standard Viewports Configured!** Top (XY), Front (XZ), Side (YZ) & Dynamic Light 3D active.")
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Viewport config error: {e}")
                self._append_chat("AI Architect", f"⚠️ Viewport setup error: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_quick_lint_map(self):
        """Runs live MAP EXPORT + Layer A craftsmanship lint in a background thread."""
        self._append_chat("Quick Action", "✅ **Running Layer A Map Inspection & Craftsmanship Lint...**")
        self._set_status("Inspecting Map...")

        def _worker():
            try:
                res = self.controller.inspect_live_scene(lint=True, include_contacts=False)
                if not res.get("ok"):
                    self._append_chat("QA Critic", f"⚠️ {res.get('error', 'Inspection failed (ensure UnrealEd is running).')}")
                else:
                    lint = res.get("lint", {})
                    metrics = lint.get("metrics", {})
                    issues = lint.get("issues", [])
                    status_icon = "✅" if lint.get("ok") else "⚠️"
                    summary = (
                        f"{status_icon} **Layer A Lint:** {lint.get('issue_count', 0)} issue(s) | "
                        f"Brushes={metrics.get('brush_count', 0)}, Polys={metrics.get('total_polygons', 0)}, "
                        f"PlayerStarts={metrics.get('player_start_count', 0)}, PathNodes={metrics.get('pathnode_count', 0)}"
                    )
                    if issues:
                        summary += "\n" + "\n".join(f"- [{i.get('code')}] {i.get('message')}" for i in issues[:5])
                    self._append_chat("QA Critic", summary)
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Quick lint error: {e}")
                self._append_chat("QA Critic", f"⚠️ Lint error: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_quick_checkpoint(self):
        """Saves a T3D checkpoint (`cockpit`) for instant rollback."""
        self._set_status("Saving Checkpoint...")

        def _worker():
            try:
                res = self.controller.tx_checkpoint(tag="cockpit")
                if res.get("success"):
                    self._append_chat("TX Manager", f"💾 **Checkpoint Saved** (`tag=cockpit`, mode=`{res.get('mode')}`).")
                else:
                    self._append_chat("TX Manager", f"⚠️ Checkpoint failed: {res.get('error')}")
                self._set_status("Ready.")
            except Exception as e:
                self._append_chat("TX Manager", f"⚠️ Checkpoint error: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_quick_undo(self):
        """Dispatches `TRANSACTION UNDO` to UnrealEd."""
        def _worker():
            try:
                res = self.controller.tx_undo()
                if res.get("success"):
                    self._append_chat("TX Manager", "↩️ **Undo executed (`TRANSACTION UNDO`).**")
                else:
                    self._append_chat("TX Manager", f"⚠️ Undo failed: {res.get('error')}")
            except Exception as e:
                self._append_chat("TX Manager", f"⚠️ Undo error: {e}")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_quick_art_direct(self):
        """Runs multi-angle VisualArtDirector critique across live UnrealEd or local T3D world."""
        self._append_chat("Art Director", "🎨 **Starting Multi-Angle Visual Critique Loop (Hero Vista, Landmark, Interior, Overview)...**")
        self._set_status("Running Art-Director Loop...")

        def _worker():
            try:
                from core.art_director import VisualArtDirector
                target_t3d: Optional[Path] = None
                sys_dir = getattr(self.controller, "system_dir", None)
                if sys_dir and Path(sys_dir).exists():
                    for cand_name in ("ValleyFortress_Complete.t3d", "DesertRuins_Complete.t3d", "MoonbaseCrater_Complete.t3d"):
                        cand = Path(sys_dir) / cand_name
                        if cand.exists():
                            target_t3d = cand
                            break
                rep = VisualArtDirector.run_art_direction_loop(
                    t3d_path=target_t3d,
                    controller=self.controller,
                    max_passes=2,
                    auto_apply=bool(target_t3d),
                )
                status_icon = "✅" if rep.get("ok") else "💡"
                lines = [
                    f"{status_icon} **Art-Direction Complete** (`passes={rep.get('passes_run')}`, `score={rep.get('initial_score')} -> {rep.get('final_score')}`)"
                ]
                for d in (rep.get("final_directives") or [])[:4]:
                    lines.append(f" • [{d.get('action')}] {d.get('reason')}")
                shots = rep.get("saved_screenshots") or []
                if shots:
                    lines.append(f"📸 Saved {len(shots)} shot(s) -> `{Path(shots[-1]).parent}`")
                self._append_chat("Art Director", "\n".join(lines))
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Art-Director error: {e}")
                self._append_chat("Art Director", f"⚠️ Art-Direction failed: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_synthesize_sculta_prop(self):
        """Synthesizes the selected hero prop recipe into Semi-Solid .t3d and UT99 _d.3d/_a.3d Vertex Mesh."""
        recipe = getattr(self, "prop_recipe_var", None)
        recipe_key = recipe.get() if recipe is not None else "fortress_statue"
        self._append_chat("Sculta", f"🗿 **Synthesizing Hero Prop `{recipe_key}` (.t3d Semi-Solid + _d.3d/_a.3d Vertex Mesh)...**")
        self._set_status(f"Synthesizing {recipe_key}...")

        def _worker():
            try:
                from core.sculta_sidecar import ScultaSidecar
                sys_dir = getattr(self.controller, "system_dir", None)
                out_dir = Path(sys_dir) / "UahScultaProps" if sys_dir and Path(sys_dir).exists() else (_REPO_ROOT / "logs" / "sculta_props")
                res = ScultaSidecar.synthesize_prop(
                    output_dir=out_dir,
                    name=recipe_key,
                    target_engine=self.config_mgr.get_active_engine_id(),
                    allow_npx_fallback=True,
                    compile_vertex_mesh=True,
                    fallback_to_procedural=True,
                    recipe=recipe_key,
                )
                if res.get("ok"):
                    t3d_conv = res.get("t3d_conversion") or {}
                    vm = res.get("vertex_mesh") or {}
                    self._append_chat(
                        "Sculta",
                        f"✅ **Hero Prop `{recipe_key}` Ready!** (`mode={res.get('source_mode')}`)\n"
                        f" • Semi-Solid Brush: `{t3d_conv.get('t3d_path')}` ({t3d_conv.get('poly_count', 0)} polys)\n"
                        f" • Binary Vertex Mesh: `{vm.get('data_path')}` + `{vm.get('anim_path')}` ({vm.get('num_verts', 0)} verts)",
                    )
                else:
                    self._append_chat("Sculta", f"⚠️ Prop synthesis failed: {res.get('error', 'unknown error')}")
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Sculta synthesis error: {e}")
                self._append_chat("Sculta", f"⚠️ Error: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _on_quick_render_t3d_preview(self):
        """Renders a zero-GPU 4-view PNG preview for a selected .t3d file."""
        path_str = filedialog.askopenfilename(
            title="Select T3D File for 4-View Preview",
            initialdir=str(self.controller.system_dir) if self.controller.system_dir.exists() else str(_REPO_ROOT),
            filetypes=[("Unreal T3D Files", "*.t3d"), ("All Files", "*.*")],
        )
        if not path_str:
            return
        self._set_status("Rendering 4-View T3D...")

        def _worker():
            try:
                from core.t3d_renderer import render_t3d_to_file
                src = Path(path_str)
                out_png = _REPO_ROOT / "logs" / "screenshots" / f"{src.stem}_quad.png"
                res = render_t3d_to_file(src, out_png, view="quad", size=1024)
                self._append_chat(
                    "T3D Renderer",
                    f"🧭 **4-View Quad Rendered:** `{out_png.name}` ({res['width']}x{res['height']}px) -> `{out_png}`",
                )
                self._set_status("Ready.")
            except Exception as e:
                self._append_chat("T3D Renderer", f"⚠️ Render failed: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _execute_direct_command(self, cmd_text: str):
        """Executes a single direct UnrealEd command."""
        self._append_chat("Direct Command", f"⚡ Executing: `{cmd_text}`")
        self._set_status(f"Running {cmd_text}...")

        def _worker():
            try:
                res = self.controller.execute_command(cmd_text)
                if res.get("success"):
                    self._append_chat("UnrealEd", f"✅ `{cmd_text}` executed successfully.")
                else:
                    self._append_chat("UnrealEd", f"⚠️ `{cmd_text}`: {res.get('error', 'Execution finished')}")
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Direct command error: {e}")
                self._append_chat("UnrealEd", f"⚠️ Error: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _launch_playtest(self):
        """Launches a live in-game playtest session."""
        self._append_chat("Playtest", "🎮 **Saving map and launching game playtest...**")
        self._set_status("Launching Playtest...")

        def _worker():
            try:
                res = self.controller.launch_playtest()
                if res.get("success"):
                    self._append_chat("AI Architect", "🚀 **Playtest Game Launched!** Enjoy testing your map.")
                else:
                    self._append_chat("AI Architect", f"⚠️ Playtest launch notice: {res.get('error', 'Check game paths')}")
                self._set_status("Ready.")
            except Exception as e:
                logger.error(f"Playtest error: {e}")
                self._append_chat("AI Architect", f"⚠️ Playtest error: {e}")
                self._set_status("Ready.")

        threading.Thread(target=_worker, daemon=True).start()

    def _open_wizard_builder(self):
        """Opens the interactive Unreal Architect Wizard Builder dialog."""
        from ui.wizard_builder_dialog import WizardBuilderDialog
        WizardBuilderDialog(self, self.controller, on_build_complete=self._on_wizard_complete)

    def _on_wizard_complete(self, message: str):
        self._append_chat("System", f"🧙 **Wizard Builder**: {message}")

    def _open_academy(self):
        """Opens the interactive Unreal Academy & Research Lab dialog."""
        from ui.academy_dialog import AcademyDialog
        AcademyDialog(self, self.controller, on_action_complete=self._on_academy_action)

    def _on_academy_action(self, message: str):
        self._append_chat("System", f"🎓 **Unreal Academy**: {message}")

    def _open_settings(self):
        SettingsDialog(self, self.config_mgr, self.controller, self.nexus, on_saved_cb=self._on_settings_saved)

    def _open_updater(self):
        """Opens the dedicated standalone Software Updater dialog."""
        from ui.updater_dialog import UpdaterDialog
        UpdaterDialog(self)

    def _open_engine_scanner(self):
        """Opens Settings with the auto-scanner modal automatically triggered."""
        dlg = SettingsDialog(self, self.config_mgr, self.controller, self.nexus, on_saved_cb=self._on_settings_saved)
        dlg._show_scan_modal()

    def _on_settings_saved(self):
        active_id = self.config_mgr.get_active_engine_id()
        self.engine_var.set(active_id)
        profiles = self.config_mgr.get_all_engine_profiles()
        self.engine_combo.configure(values=list(profiles.keys()))
        self._switch_and_initialize_engine(active_id, force_recheck=True, is_startup=False)

    def _start_update_check_thread(self):
        """Silently checks for updates in the background on startup."""
        def _check():
            try:
                from core.update_engine import UpdateEngine
                res = UpdateEngine.check_for_updates()
                if res.get("update_available"):
                    latest_ver = res.get("latest_version")
                    def _notify():
                        self.upd_btn.configure(
                            text=f"🚀 UPDATE (v{latest_ver})",
                            bg="#ea580c",
                            fg="#ffffff",
                            font=("Segoe UI", 8, "bold"),
                        )
                        self._append_chat(
                            "System",
                            f"🚀 **New Update Available (v{latest_ver})!** Click **🚀 UPDATE** in the top bar to download and install.",
                        )
                    self.after(0, _notify)
            except Exception as e:
                logger.debug(f"Background update check skipped: {e}")

        threading.Thread(target=_check, daemon=True).start()

    def _update_status_pill(self, conn: bool):
        try:
            if not self.winfo_exists():
                return
            if conn:
                self.status_pill.configure(text="● ONLINE", fg="#22c55e", bg="#14532d")
            else:
                self.status_pill.configure(text="● OFFLINE", fg="#ef4444", bg="#450a0a")
        except Exception:
            pass

    def _start_status_poll_thread(self):
        def _poll():
            while True:
                try:
                    conn = self.controller.is_connected()
                    self.after(0, lambda c=conn: self._update_status_pill(c))
                except Exception:
                    pass
                time.sleep(3.0)

        threading.Thread(target=_poll, daemon=True).start()


if __name__ == "__main__":
    import argparse
    import platform

    setup_global_exception_handlers()

    parser = argparse.ArgumentParser(description="Standalone Unreal AI Agent Harness Cockpit")
    parser.add_argument("--engine", type=str, default=None, help="Initial engine profile ID (e.g. ut99_goty, ut99_utron, ut2004)")
    parser.add_argument("--trace", action="store_true", help="Enable high-granularity TRACE logging")
    parser.add_argument("--debug", action="store_true", help="Enable DEBUG logging")
    parser.add_argument("--log-level", type=str, default=None, help="Explicit log level: TRACE, DEBUG, INFO, WARN, ERROR")
    args, _ = parser.parse_known_args()

    if args.trace:
        set_global_log_level("TRACE")
    elif args.debug:
        set_global_log_level("DEBUG")
    elif args.log_level:
        set_global_log_level(args.log_level)

    logger.info("=" * 70)
    logger.info("⚡ STARTING UNREAL AGENT HARNESS COCKPIT")
    logger.info(f"Python Executable : {sys.executable} (v{platform.python_version()})")
    logger.info(f"OS Platform       : {platform.platform()} ({platform.machine()})")
    logger.info(f"Process PID       : {os.getpid()}")
    logger.info(f"PyWin32 Support   : {HAS_PYWIN32}")
    logger.info(f"Target Engine     : {args.engine or 'Default (from config)'}")
    logger.info("=" * 70)

    try:
        app = StandaloneHarnessCockpit(engine_id=args.engine)
        app.mainloop()
        logger.info("Agent Harness UI exited cleanly.")
    except Exception as e:
        crash_file = write_crash_report(sys.exc_info()[0], sys.exc_info()[1], sys.exc_info()[2], context="Cockpit Main Loop")
        logger.critical(f"FATAL: Harness Cockpit crashed: {e}", exc_info=True)
        flush_all_logs()
        try:
            messagebox.showerror(
                "Agent Harness Fatal Crash",
                f"The Agent Harness encountered an unexpected error:\n\n{e}\n\n"
                f"Detailed diagnostics written to:\n{crash_file}",
            )
        except Exception:
            pass
        sys.exit(1)

