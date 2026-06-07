from __future__ import annotations

import json
import os
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from app_config import APP_NAME, APP_ROOT, APP_VERSION, CUSTOM_INSTANCES_DIR, DOCS_DIR, EXPERIMENTS_DIR, SAMPLES_DIR
from benchmark import run_benchmark, write_benchmark_csv
from logging_setup import configure_logging
from model import Instance, Solution
from output import write_solution
from parser import parse_instance
from reporting import write_solution_report
from scoring import Evaluation, evaluate
from solver import SolverConfig, solve
from validation import validate_instance, validate_or_raise


class OptimizerGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{APP_NAME} v{APP_VERSION}")
        self.geometry("1320x820")
        self.minsize(900, 560)
        self.logger = configure_logging()

        self.input_path = tk.StringVar(value=str(SAMPLES_DIR / "sample_instance.json"))
        self.output_path = tk.StringVar(value=str(EXPERIMENTS_DIR / "gui_solution.json"))
        self.output_format = tk.StringVar(value="json")
        self.time_limit = tk.DoubleVar(value=5.0)
        self.seed = tk.IntVar(value=7)
        self.use_sa = tk.BooleanVar(value=True)
        self.use_lns = tk.BooleanVar(value=True)
        self.time_value = tk.IntVar(value=0)
        self.status_text = tk.StringVar(value="Step 1: choose or create an instance. Step 2: click Run Solver.")
        self.summary_text = tk.StringVar(value="No solution loaded.")
        self.command_preview = tk.StringVar(value="")
        self.sample_choice = tk.StringVar(value="sample_instance.json")
        self.is_playing_timeline = False

        self.instance: Instance | None = None
        self.solution: Solution | None = None
        self.evaluation: Evaluation | None = None
        self.result_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.run_button: ttk.Button | None = None
        self.progressbar: ttk.Progressbar | None = None
        self.time_slider: ttk.Scale | None = None
        self.time_label: ttk.Label | None = None
        self.log_text: tk.Text | None = None
        self.logo_canvas: tk.Canvas | None = None
        self.play_button: ttk.Button | None = None
        self.table: ttk.Treeview
        self.canvas: tk.Canvas

        self._configure_styles()
        self._build_menu()
        self._build_ui()
        self._wire_traces()
        self._refresh_sample_choice()
        self._try_load_instance()
        self._update_command_preview()
        self.logger.info("GUI started version=%s", APP_VERSION)

    def _configure_styles(self) -> None:
        style = ttk.Style(self)
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=(10, 8))
        style.configure("Action.TButton", padding=(8, 6))
        style.configure("Step.TLabel", font=("Segoe UI", 9, "bold"), foreground="#0f172a")
        style.configure("Hint.TLabel", foreground="#475569")
        style.configure("Title.TLabel", font=("Segoe UI", 12, "bold"))

    def _build_menu(self) -> None:
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="Load Instance...", command=self._browse_input)
        file_menu.add_command(label="Create Custom Instance...", command=self._open_instance_builder)
        file_menu.add_command(label="Load JSON Sample", command=lambda: self._load_sample("sample_instance.json"))
        file_menu.add_command(label="Load Text Sample", command=lambda: self._load_sample("sample_instance.txt"))
        file_menu.add_separator()
        file_menu.add_command(label="Run Solver", command=self._run_solver)
        file_menu.add_command(label="Validate Input", command=self._validate_current_instance)
        file_menu.add_command(label="Export Report...", command=self._export_report)
        file_menu.add_command(label="Run Benchmark", command=self._run_benchmark)
        file_menu.add_command(label="Save Current Solution As...", command=self._save_current_solution_as)
        file_menu.add_separator()
        file_menu.add_command(label="Open Output File", command=self._open_output_file)
        file_menu.add_command(label="Open Output Folder", command=self._open_output_folder)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menu.add_cascade(label="File", menu=file_menu)

        preset_menu = tk.Menu(menu, tearoff=False)
        preset_menu.add_command(label="Fast Demo", command=lambda: self._apply_preset(1.0, True, False))
        preset_menu.add_command(label="Balanced", command=lambda: self._apply_preset(5.0, True, True))
        preset_menu.add_command(label="Competition", command=lambda: self._apply_preset(30.0, True, True))
        menu.add_cascade(label="Presets", menu=preset_menu)

        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label="Open User Guide", command=self._open_user_guide)
        help_menu.add_command(label="Show Help", command=self._show_help)
        menu.add_cascade(label="Help", menu=help_menu)
        self.configure(menu=menu)

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=0)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        sidebar = ttk.Frame(self)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.columnconfigure(0, weight=1)
        sidebar.rowconfigure(0, weight=1)

        sidebar_canvas = tk.Canvas(sidebar, width=360, highlightthickness=0)
        sidebar_canvas.grid(row=0, column=0, sticky="nsew")
        sidebar_scrollbar = ttk.Scrollbar(sidebar, orient="vertical", command=sidebar_canvas.yview)
        sidebar_scrollbar.grid(row=0, column=1, sticky="ns")
        sidebar_canvas.configure(yscrollcommand=sidebar_scrollbar.set)

        controls = ttk.Frame(sidebar_canvas, padding=12)
        controls.columnconfigure(0, weight=1)
        controls_window = sidebar_canvas.create_window((0, 0), window=controls, anchor="nw")

        def resize_sidebar_content(event: tk.Event) -> None:
            sidebar_canvas.itemconfigure(controls_window, width=event.width)

        def update_scroll_region(_event: tk.Event) -> None:
            sidebar_canvas.configure(scrollregion=sidebar_canvas.bbox("all"))

        sidebar_canvas.bind("<Configure>", resize_sidebar_content)
        controls.bind("<Configure>", update_scroll_region)

        def scroll_sidebar(event: tk.Event) -> str | None:
            widget = self.winfo_containing(event.x_root, event.y_root)
            while widget is not None:
                if widget == sidebar:
                    if getattr(event, "num", None) == 4:
                        direction = -1
                    elif getattr(event, "num", None) == 5:
                        direction = 1
                    else:
                        direction = int(-1 * (event.delta / 120)) if event.delta else 0
                    if direction:
                        sidebar_canvas.yview_scroll(direction, "units")
                    return "break"
                widget = getattr(widget, "master", None)
            return None

        self.bind_all("<MouseWheel>", scroll_sidebar)
        self.bind_all("<Button-4>", scroll_sidebar)
        self.bind_all("<Button-5>", scroll_sidebar)

        self._build_corner_logo(controls, row=0)
        self._build_quick_start(controls, row=1)
        self._build_file_controls(controls, row=2)
        self._build_parameter_controls(controls, row=3)
        self._build_action_controls(controls, row=4)
        self._build_summary_controls(controls, row=5)
        self._build_command_controls(controls, row=6)
        controls.rowconfigure(6, weight=1)

        content = ttk.Frame(self, padding=(0, 12, 12, 12))
        content.grid(row=0, column=1, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(1, weight=1)

        self._build_timeline(content)
        self._build_visual_area(content)

    def _build_corner_logo(self, parent: ttk.Frame, row: int) -> None:
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        frame.columnconfigure(0, weight=1)
        self.logo_canvas = tk.Canvas(frame, width=330, height=88, bg="white", highlightthickness=1, highlightbackground="#dbeafe")
        self.logo_canvas.grid(row=0, column=0, sticky="ew")
        self.logo_canvas.bind("<Configure>", lambda _event: self._draw_corner_logo())

    def _draw_corner_logo(self) -> None:
        if self.logo_canvas is None:
            return
        canvas = self.logo_canvas
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        navy = "#001f3f"
        orange = "#ff6b00"
        blue = "#0ea5e9"

        canvas.create_rectangle(0, 0, width, height, fill="white", outline="")
        canvas.create_rectangle(0, height - 4, width, height, fill=blue, outline="")
        canvas.create_line(14, height - 14, 84, height - 14, 102, height - 7, 142, height - 7, fill=blue, width=2)
        canvas.create_oval(138, height - 12, 148, height - 2, outline=blue, width=2)

        x = 14
        y = 13
        canvas.create_polygon(x + 4, y + 44, x + 104, y + 44, x + 91, y + 58, x + 30, y + 58, fill=navy, outline=navy)
        canvas.create_line(x + 20, y + 44, x + 20, y + 22, x + 77, y + 22, x + 77, y + 44, fill=navy, width=4)
        canvas.create_line(x + 28, y + 45, x + 33, y + 22, x + 38, y + 45, fill=navy, width=2)
        canvas.create_line(x + 68, y + 45, x + 74, y + 22, x + 80, y + 45, fill=navy, width=2)
        canvas.create_line(x + 47, y + 22, x + 47, y + 34, fill=navy, width=2)
        canvas.create_oval(x + 43, y + 33, x + 52, y + 42, fill=navy, outline=navy)

        canvas.create_polygon(x + 28, y + 35, x + 50, y + 29, x + 50, y + 48, x + 28, y + 48, fill=orange, outline="white", width=1)
        canvas.create_polygon(x + 50, y + 29, x + 72, y + 35, x + 72, y + 48, x + 50, y + 48, fill=orange, outline="white", width=1)
        canvas.create_polygon(x + 20, y + 48, x + 50, y + 40, x + 50, y + 58, x + 20, y + 58, fill=orange, outline="white", width=1)
        canvas.create_polygon(x + 50, y + 40, x + 84, y + 48, x + 84, y + 58, x + 50, y + 58, fill="#0284c7", outline="white", width=1)

        text_x = 128
        canvas.create_text(text_x, 27, text="GRAND", anchor="w", fill=navy, font=("Segoe UI Black", 16, "bold"))
        canvas.create_text(text_x + 86, 27, text="SHIPYARD", anchor="w", fill=orange, font=("Segoe UI Black", 16, "bold"))
        canvas.create_text(text_x, 51, text="PUZZLE", anchor="w", fill=navy, font=("Segoe UI Black", 16, "bold"))
        canvas.create_text(text_x + 100, 53, text="Optimizer", anchor="w", fill="#475569", font=("Segoe UI", 10, "bold"))

    def _build_quick_start(self, parent: ttk.Frame, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Start Here", padding=10)
        box.grid(row=row, column=0, sticky="ew")
        box.columnconfigure(0, weight=1)
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text="1. Choose an example or create your own", style="Step.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(box, text="Examples are ready to run. Custom input opens a simple block editor.", style="Hint.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(2, 6)
        )
        self.sample_box = ttk.Combobox(box, textvariable=self.sample_choice, state="readonly")
        self.sample_box.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Button(box, text="Load Selected Example", command=self._load_selected_sample).grid(
            row=3, column=0, columnspan=2, sticky="ew"
        )
        ttk.Button(box, text="Use JSON Sample", command=lambda: self._load_sample("sample_instance.json")).grid(
            row=4, column=0, sticky="ew", padx=(0, 4), pady=(8, 0)
        )
        ttk.Button(box, text="Use Text Sample", command=lambda: self._load_sample("sample_instance.txt")).grid(
            row=4, column=1, sticky="ew", padx=(4, 0), pady=(8, 0)
        )
        ttk.Button(box, text="Create Custom Instance", command=self._open_instance_builder, style="Action.TButton").grid(
            row=5, column=0, columnspan=2, sticky="ew", pady=(8, 0)
        )
        ttk.Label(box, text="2. Run and inspect", style="Step.TLabel").grid(row=6, column=0, columnspan=2, sticky="w", pady=(12, 0))
        ttk.Button(box, text="Run Sample Now", command=self._run_sample_now, style="Primary.TButton").grid(
            row=7, column=0, columnspan=2, sticky="ew", pady=(6, 0)
        )

    def _build_file_controls(self, parent: ttk.Frame, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Files", padding=10)
        box.grid(row=row, column=0, sticky="ew", pady=(12, 0))
        box.columnconfigure(0, weight=1)

        ttk.Label(box, text="Input instance").grid(row=0, column=0, sticky="w")
        self._path_row(box, row=1, variable=self.input_path, browse_command=self._browse_input, open_command=self._open_input_file)

        ttk.Label(box, text="Output file").grid(row=2, column=0, sticky="w", pady=(10, 0))
        self._path_row(box, row=3, variable=self.output_path, browse_command=self._browse_output, open_command=self._open_output_file)

        format_row = ttk.Frame(box)
        format_row.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        format_row.columnconfigure(1, weight=1)
        ttk.Label(format_row, text="Output format").grid(row=0, column=0, sticky="w", padx=(0, 8))
        format_box = ttk.Combobox(format_row, textvariable=self.output_format, values=("json", "txt"), state="readonly", width=8)
        format_box.grid(row=0, column=1, sticky="w")
        format_box.bind("<<ComboboxSelected>>", lambda _event: self._sync_output_extension())

    def _build_parameter_controls(self, parent: ttk.Frame, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Solver Settings", padding=10)
        box.grid(row=row, column=0, sticky="ew", pady=(12, 0))
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text="Time limit (s)").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Spinbox(box, from_=0.2, to=300.0, increment=0.5, textvariable=self.time_limit, width=10).grid(
            row=0, column=1, sticky="ew", pady=4
        )
        ttk.Label(box, text="Seed").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Spinbox(box, from_=1, to=999999, increment=1, textvariable=self.seed, width=10).grid(
            row=1, column=1, sticky="ew", pady=4
        )
        ttk.Checkbutton(box, text="Large Neighborhood Search", variable=self.use_lns).grid(
            row=2, column=0, columnspan=2, sticky="w", pady=(8, 2)
        )
        ttk.Checkbutton(box, text="Simulated Annealing", variable=self.use_sa).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=2
        )

        presets = ttk.Frame(box)
        presets.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        presets.columnconfigure(0, weight=1)
        presets.columnconfigure(1, weight=1)
        presets.columnconfigure(2, weight=1)
        ttk.Button(presets, text="Fast", command=lambda: self._apply_preset(1.0, True, False)).grid(
            row=0, column=0, sticky="ew", padx=(0, 3)
        )
        ttk.Button(presets, text="Balanced", command=lambda: self._apply_preset(5.0, True, True)).grid(
            row=0, column=1, sticky="ew", padx=3
        )
        ttk.Button(presets, text="Competition", command=lambda: self._apply_preset(30.0, True, True)).grid(
            row=0, column=2, sticky="ew", padx=(3, 0)
        )

    def _build_action_controls(self, parent: ttk.Frame, row: int) -> None:
        box = ttk.Frame(parent)
        box.grid(row=row, column=0, sticky="ew", pady=(12, 0))
        box.columnconfigure(0, weight=1)
        box.columnconfigure(1, weight=1)

        ttk.Button(box, text="Load Instance", command=self._try_load_instance).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        self.run_button = ttk.Button(box, text="Run Solver", command=self._run_solver, style="Primary.TButton")
        self.run_button.grid(row=0, column=1, sticky="ew", padx=(4, 0))
        ttk.Button(box, text="Save As...", command=self._save_current_solution_as).grid(
            row=1, column=0, sticky="ew", padx=(0, 4), pady=(8, 0)
        )
        ttk.Button(box, text="Open Output Folder", command=self._open_output_folder).grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=(8, 0)
        )
        ttk.Button(box, text="Validate Input", command=self._validate_current_instance).grid(
            row=2, column=0, sticky="ew", padx=(0, 4), pady=(8, 0)
        )
        ttk.Button(box, text="Export Report", command=self._export_report).grid(
            row=2, column=1, sticky="ew", padx=(4, 0), pady=(8, 0)
        )
        ttk.Button(box, text="Run Benchmark", command=self._run_benchmark).grid(
            row=3, column=0, sticky="ew", padx=(0, 4), pady=(8, 0)
        )
        ttk.Button(box, text="Clear Log", command=self._clear_log).grid(
            row=3, column=1, sticky="ew", padx=(4, 0), pady=(8, 0)
        )
        self.progressbar = ttk.Progressbar(box, mode="indeterminate")
        self.progressbar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        ttk.Label(parent, textvariable=self.status_text, foreground="#047857", wraplength=340).grid(
            row=row + 1, column=0, sticky="ew", pady=(8, 0)
        )

    def _build_summary_controls(self, parent: ttk.Frame, row: int) -> None:
        box = ttk.LabelFrame(parent, text="Solution Summary", padding=10)
        box.grid(row=row + 1, column=0, sticky="nsew", pady=(12, 0))
        ttk.Label(box, textvariable=self.summary_text, justify="left", wraplength=340).pack(anchor="nw", fill="both")

    def _build_command_controls(self, parent: ttk.Frame, row: int) -> None:
        box = ttk.LabelFrame(parent, text="CLI Command Preview", padding=10)
        box.grid(row=row + 1, column=0, sticky="ew", pady=(12, 0))
        box.columnconfigure(0, weight=1)
        ttk.Label(box, textvariable=self.command_preview, justify="left", wraplength=330).grid(row=0, column=0, sticky="ew")
        ttk.Button(box, text="Copy Command", command=self._copy_command).grid(row=1, column=0, sticky="ew", pady=(8, 0))

    def _build_timeline(self, parent: ttk.Frame) -> None:
        top = ttk.Frame(parent)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top.columnconfigure(0, weight=1)
        self.time_label = ttk.Label(top, text="Time: 0", font=("Segoe UI", 10, "bold"))
        self.time_label.grid(row=0, column=0, sticky="w")
        timeline_actions = ttk.Frame(top)
        timeline_actions.grid(row=0, column=1, sticky="e")
        self.play_button = ttk.Button(timeline_actions, text="Play", command=self._toggle_timeline_playback)
        self.play_button.grid(row=0, column=0, padx=(0, 4))
        ttk.Button(timeline_actions, text="Reset", command=self._reset_timeline).grid(row=0, column=1)
        self.time_slider = ttk.Scale(top, from_=0, to=1, orient="horizontal", command=self._on_time_change)
        self.time_slider.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def _build_visual_area(self, parent: ttk.Frame) -> None:
        visual = ttk.PanedWindow(parent, orient="vertical")
        visual.grid(row=1, column=0, sticky="nsew")

        canvas_frame = ttk.Frame(visual)
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(canvas_frame, bg="white", highlightthickness=1, highlightbackground="#d4d4d8")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        visual.add(canvas_frame, weight=4)

        bottom = ttk.Notebook(visual)
        table_frame = ttk.Frame(bottom, padding=4)
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        columns = ("id", "x", "y", "w", "h", "start", "end", "rotated")
        self.table = ttk.Treeview(table_frame, columns=columns, show="headings", height=9)
        for column in columns:
            self.table.heading(column, text=column.upper())
            self.table.column(column, width=90 if column == "id" else 70, anchor="center")
        self.table.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.table.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.table.configure(yscrollcommand=scrollbar.set)

        log_frame = ttk.Frame(bottom, padding=4)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        self.log_text = tk.Text(log_frame, height=9, wrap="word", state="disabled", bg="#fafafa")
        self.log_text.grid(row=0, column=0, sticky="nsew")
        log_scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        log_scrollbar.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=log_scrollbar.set)

        bottom.add(table_frame, text="Placements")
        bottom.add(log_frame, text="Log")
        visual.add(bottom, weight=1)
        self.canvas.bind("<Configure>", lambda _event: self._draw_layout())

    def _wire_traces(self) -> None:
        for variable in (self.input_path, self.output_path, self.output_format, self.time_limit, self.seed, self.use_sa, self.use_lns):
            variable.trace_add("write", lambda *_args: self._update_command_preview())

    def _path_row(self, parent: ttk.Frame, row: int, variable: tk.StringVar, browse_command, open_command) -> None:
        frame = ttk.Frame(parent)
        frame.grid(row=row, column=0, sticky="ew", pady=(4, 0))
        frame.columnconfigure(0, weight=1)
        ttk.Entry(frame, textvariable=variable).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(frame, text="Browse", command=browse_command).grid(row=0, column=1, padx=(0, 4))
        ttk.Button(frame, text="Open", command=open_command).grid(row=0, column=2)

    def _browse_input(self) -> None:
        selected = filedialog.askopenfilename(
            title="Select input instance",
            initialdir=APP_ROOT,
            filetypes=[("Supported inputs", "*.json *.csv *.txt"), ("JSON", "*.json"), ("CSV", "*.csv"), ("Text", "*.txt"), ("All files", "*.*")],
        )
        if selected:
            self.input_path.set(selected)
            self._try_load_instance()

    def _browse_output(self) -> None:
        selected = filedialog.asksaveasfilename(
            title="Select output file",
            initialdir=EXPERIMENTS_DIR,
            defaultextension=f".{self.output_format.get()}",
            filetypes=[("JSON solution", "*.json"), ("Text solution", "*.txt"), ("All files", "*.*")],
        )
        if selected:
            self.output_path.set(selected)
            suffix = Path(selected).suffix.lower().lstrip(".")
            if suffix in {"json", "txt"}:
                self.output_format.set(suffix)

    def _load_sample(self, filename: str) -> None:
        self.input_path.set(str(SAMPLES_DIR / filename))
        self.output_format.set("json")
        self.output_path.set(str(EXPERIMENTS_DIR / f"{Path(filename).stem}_gui_solution.json"))
        self._try_load_instance()

    def _load_selected_sample(self) -> None:
        if not self.sample_choice.get():
            messagebox.showinfo("No example selected", "Choose an example instance first.")
            return
        self._load_sample(self.sample_choice.get())

    def _open_instance_builder(self) -> None:
        builder = InstanceBuilder(self, self._load_created_instance)
        builder.focus()

    def _load_created_instance(self, path: Path) -> None:
        self.input_path.set(str(path))
        self.output_format.set("json")
        self.output_path.set(str(EXPERIMENTS_DIR / f"{path.stem}_solution.json"))
        self._refresh_sample_choice()
        self._try_load_instance()

    def _run_sample_now(self) -> None:
        self._load_sample("sample_instance.json")
        self._run_solver()

    def _apply_preset(self, time_limit: float, use_lns: bool, use_sa: bool) -> None:
        self.time_limit.set(time_limit)
        self.use_lns.set(use_lns)
        self.use_sa.set(use_sa)
        self._log(f"Applied preset: time={time_limit}s, LNS={use_lns}, SA={use_sa}")

    def _refresh_sample_choice(self) -> None:
        sample_files = sorted(
            path.name
            for path in SAMPLES_DIR.glob("*")
            if path.suffix.lower() in {".json", ".csv", ".txt"}
        )
        if hasattr(self, "sample_box"):
            self.sample_box.configure(values=sample_files)
        if sample_files and self.sample_choice.get() not in sample_files:
            self.sample_choice.set(sample_files[0])

    def _try_load_instance(self) -> None:
        try:
            self.instance = parse_instance(self.input_path.get())
            validate_or_raise(self.instance)
            self.solution = None
            self.evaluation = None
            self._configure_time_slider()
            self._clear_table()
            self.summary_text.set(self._instance_summary(self.instance))
            self.status_text.set("Instance loaded.")
            self._log(f"Loaded instance: {self.input_path.get()}")
            self.logger.info("Loaded instance path=%s blocks=%s", self.input_path.get(), len(self.instance.blocks))
            self._draw_layout()
        except Exception as error:
            self.status_text.set("Failed to load instance.")
            self._log(f"Load error: {error}")
            self.logger.exception("Load error")
            messagebox.showerror("Load error", str(error))

    def _run_solver(self) -> None:
        if self.instance is None:
            self._try_load_instance()
        if self.instance is None:
            return

        try:
            time_limit = max(0.2, float(self.time_limit.get()))
            seed = int(self.seed.get())
        except (tk.TclError, ValueError):
            messagebox.showerror("Invalid parameters", "Time limit and seed must be valid numbers.")
            return

        output = Path(self.output_path.get())
        output.parent.mkdir(parents=True, exist_ok=True)
        config = SolverConfig(
            time_limit=time_limit,
            seed=seed,
            use_sa=bool(self.use_sa.get()),
            use_lns=bool(self.use_lns.get()),
            verbose=False,
        )

        self.status_text.set("Running optimizer...")
        self._log(
            f"Run started: time={config.time_limit}s, seed={config.seed}, "
            f"LNS={config.use_lns}, SA={config.use_sa}"
        )
        self.logger.info(
            "GUI run started instance=%s time=%s seed=%s lns=%s sa=%s",
            self.instance.name,
            config.time_limit,
            config.seed,
            config.use_lns,
            config.use_sa,
        )
        if self.run_button is not None:
            self.run_button.configure(state="disabled")
        if self.progressbar is not None:
            self.progressbar.start(12)

        output_format = self.output_format.get()
        thread = threading.Thread(target=self._solve_worker, args=(self.instance, config, output, output_format), daemon=True)
        thread.start()
        self.after(100, self._poll_result_queue)

    def _validate_current_instance(self) -> None:
        if self.instance is None:
            self._try_load_instance()
        if self.instance is None:
            return

        issues = validate_instance(self.instance)
        if issues:
            message = "\n".join(issues)
            self.status_text.set("Validation found issues.")
            self._log(f"Validation issues:\n{message}")
            messagebox.showwarning("Validation issues", message)
            return

        self.status_text.set("Input is valid.")
        self._log("Validation passed.")
        messagebox.showinfo("Validation passed", "The current instance is valid.")

    def _export_report(self) -> None:
        if self.solution is None or self.evaluation is None:
            messagebox.showinfo("No solution", "Run the solver first, then export a report.")
            return

        default_name = f"{self.solution.instance.name}_report.md"
        selected = filedialog.asksaveasfilename(
            title="Export solution report",
            initialdir=EXPERIMENTS_DIR,
            initialfile=default_name,
            defaultextension=".md",
            filetypes=[("Markdown report", "*.md"), ("All files", "*.*")],
        )
        if not selected:
            return

        path = write_solution_report(self.solution, selected, self.evaluation)
        self.status_text.set(f"Report exported to {path}")
        self._log(f"Exported report: {path}")

    def _run_benchmark(self) -> None:
        sample_paths = sorted(path for path in SAMPLES_DIR.glob("*") if path.suffix.lower() in {".json", ".csv", ".txt"})
        if not sample_paths:
            messagebox.showinfo("No samples", "No sample files are available to benchmark.")
            return

        self.status_text.set("Running benchmark across sample instances...")
        self._log("Benchmark started: all samples, seeds=1,2,3, time=0.5s")
        if self.progressbar is not None:
            self.progressbar.start(12)

        thread = threading.Thread(target=self._benchmark_worker, args=(sample_paths,), daemon=True)
        thread.start()
        self.after(100, self._poll_result_queue)

    def _benchmark_worker(self, sample_paths: list[Path]) -> None:
        try:
            results = run_benchmark(sample_paths, seeds=[1, 2, 3], time_limit=0.5)
            output = write_benchmark_csv(results, EXPERIMENTS_DIR / "benchmark.csv")
            self.result_queue.put(("benchmark", (results, output)))
        except Exception as error:
            self.result_queue.put(("error", error))

    def _solve_worker(self, instance: Instance, config: SolverConfig, output: Path, output_format: str) -> None:
        try:
            solution = solve(instance, config)
            write_solution(solution, output, fmt=output_format)
            evaluation = evaluate(solution)
            self.result_queue.put(("success", (solution, evaluation, output)))
        except Exception as error:
            self.result_queue.put(("error", error))

    def _poll_result_queue(self) -> None:
        try:
            kind, payload = self.result_queue.get_nowait()
        except queue.Empty:
            self.after(100, self._poll_result_queue)
            return

        if self.run_button is not None:
            self.run_button.configure(state="normal")
        if self.progressbar is not None:
            self.progressbar.stop()

        if kind == "error":
            self.status_text.set("Solver failed.")
            self._log(f"Solver error: {payload}")
            self.logger.error("Solver error: %s", payload)
            messagebox.showerror("Solver error", str(payload))
            return

        if kind == "benchmark":
            results, output = payload  # type: ignore[misc]
            feasible = sum(1 for item in results if item.feasible)
            best_score = max((item.score for item in results), default=0.0)
            self.status_text.set(f"Benchmark finished. Wrote {output}")
            self._log(f"Benchmark finished: runs={len(results)}, feasible={feasible}, best_score={best_score:.2f}, output={output}")
            messagebox.showinfo("Benchmark finished", f"Runs: {len(results)}\nFeasible: {feasible}\nBest score: {best_score:.2f}\nOutput: {output}")
            return

        solution, evaluation, output = payload  # type: ignore[misc]
        self.solution = solution
        self.evaluation = evaluation
        self._configure_time_slider()
        self._populate_table()
        self._draw_layout()
        self.summary_text.set(self._solution_summary(solution, evaluation))
        self.status_text.set(f"Finished. Wrote {output}")
        self._log(
            f"Run finished: placed={len(solution.placements)}/{len(solution.instance.blocks)}, "
            f"feasible={evaluation.feasible}, score={evaluation.score:.2f}, output={output}"
        )
        self.logger.info(
            "GUI run finished instance=%s placed=%s/%s feasible=%s score=%.2f output=%s",
            solution.instance.name,
            len(solution.placements),
            len(solution.instance.blocks),
            evaluation.feasible,
            evaluation.score,
            output,
        )

    def _save_current_solution_as(self) -> None:
        if self.solution is None:
            messagebox.showinfo("No solution", "Run the solver first, then save the solution.")
            return

        selected = filedialog.asksaveasfilename(
            title="Save current solution as",
            initialdir=EXPERIMENTS_DIR,
            defaultextension=f".{self.output_format.get()}",
            filetypes=[("JSON solution", "*.json"), ("Text solution", "*.txt"), ("All files", "*.*")],
        )
        if not selected:
            return

        path = Path(selected)
        fmt = path.suffix.lower().lstrip(".") if path.suffix.lower().lstrip(".") in {"json", "txt"} else self.output_format.get()
        write_solution(self.solution, path, fmt=fmt)
        self.output_path.set(str(path))
        self.output_format.set(fmt)
        self.status_text.set(f"Saved current solution to {path}")
        self._log(f"Saved solution: {path}")

    def _configure_time_slider(self) -> None:
        instance = self.solution.instance if self.solution else self.instance
        if instance is None:
            return

        min_time = min((block.start for block in instance.blocks), default=0)
        max_time = max((block.end for block in instance.blocks), default=1)
        self.time_value.set(min_time)
        if self.time_slider is not None:
            self.time_slider.configure(from_=min_time, to=max_time)
            self.time_slider.set(min_time)
        self._set_time_label(min_time)

    def _on_time_change(self, value: str) -> None:
        current = int(round(float(value)))
        self.time_value.set(current)
        self._set_time_label(current)
        self._draw_layout()

    def _toggle_timeline_playback(self) -> None:
        self.is_playing_timeline = not self.is_playing_timeline
        if self.play_button is not None:
            self.play_button.configure(text="Stop" if self.is_playing_timeline else "Play")
        if self.is_playing_timeline:
            self._advance_timeline()

    def _advance_timeline(self) -> None:
        if not self.is_playing_timeline or self.time_slider is None:
            return

        current = self.time_value.get()
        end = int(float(self.time_slider.cget("to")))
        start = int(float(self.time_slider.cget("from")))
        next_value = start if current >= end else current + 1
        self.time_slider.set(next_value)
        self.after(700, self._advance_timeline)

    def _reset_timeline(self) -> None:
        if self.time_slider is None:
            return
        start = int(float(self.time_slider.cget("from")))
        self.time_slider.set(start)
        self.is_playing_timeline = False
        if self.play_button is not None:
            self.play_button.configure(text="Play")

    def _set_time_label(self, value: int) -> None:
        if self.time_label is not None:
            self.time_label.configure(text=f"Time: {value}")

    def _populate_table(self) -> None:
        self._clear_table()
        if self.solution is None:
            return
        for placement in sorted(self.solution.placements.values(), key=lambda item: item.block_id):
            self.table.insert(
                "",
                "end",
                values=(
                    placement.block_id,
                    placement.x,
                    placement.y,
                    placement.width,
                    placement.height,
                    placement.start,
                    placement.end,
                    "yes" if placement.rotated else "no",
                ),
            )

    def _clear_table(self) -> None:
        for item in self.table.get_children():
            self.table.delete(item)

    def _draw_layout(self) -> None:
        self.canvas.delete("all")
        instance = self.solution.instance if self.solution else self.instance
        if instance is None:
            return

        canvas_width = max(1, self.canvas.winfo_width())
        canvas_height = max(1, self.canvas.winfo_height())
        margin = 38
        usable_width = max(1, canvas_width - margin * 2)
        usable_height = max(1, canvas_height - margin * 2)
        scale = min(usable_width / max(1, instance.yard.width), usable_height / max(1, instance.yard.height))
        origin_x = margin
        origin_y = canvas_height - margin
        yard_right = origin_x + instance.yard.width * scale
        yard_top = origin_y - instance.yard.height * scale

        self.canvas.create_rectangle(origin_x, yard_top, yard_right, origin_y, outline="#18181b", width=2)
        self.canvas.create_text(
            origin_x,
            yard_top - 18,
            text=f"Yard {instance.yard.width} x {instance.yard.height}",
            anchor="w",
            fill="#18181b",
            font=("Segoe UI", 10, "bold"),
        )

        if self.solution is None:
            self.canvas.create_text(
                canvas_width / 2,
                canvas_height / 2,
                text="Click Run Solver to visualize the layout.",
                fill="#71717a",
                font=("Segoe UI", 12, "bold"),
            )
            return

        current_time = self.time_value.get()
        active = [
            placement for placement in self.solution.placements.values() if placement.start <= current_time < placement.end
        ]
        inactive = [
            placement for placement in self.solution.placements.values() if not (placement.start <= current_time < placement.end)
        ]

        for placement in inactive:
            self._draw_placement(placement, origin_x, origin_y, scale, fill="#f4f4f5", outline="#d4d4d8", text_color="#a1a1aa")
        for index, placement in enumerate(sorted(active, key=lambda item: item.block_id)):
            self._draw_placement(
                placement,
                origin_x,
                origin_y,
                scale,
                fill=PALETTE[index % len(PALETTE)],
                outline="#064e3b",
                text_color="#111827",
            )

        self.canvas.create_text(
            origin_x,
            origin_y + 22,
            text=f"Active blocks at time {current_time}: {len(active)}",
            anchor="w",
            fill="#047857",
            font=("Segoe UI", 10, "bold"),
        )

    def _draw_placement(self, placement, origin_x: float, origin_y: float, scale: float, fill: str, outline: str, text_color: str) -> None:
        x1 = origin_x + placement.x * scale
        y1 = origin_y - (placement.y + placement.height) * scale
        x2 = origin_x + (placement.x + placement.width) * scale
        y2 = origin_y - placement.y * scale
        self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=outline, width=1)
        if (x2 - x1) > 28 and (y2 - y1) > 18:
            self.canvas.create_text(
                (x1 + x2) / 2,
                (y1 + y2) / 2,
                text=placement.block_id,
                fill=text_color,
                font=("Segoe UI", 9, "bold"),
            )

    def _sync_output_extension(self) -> None:
        path = Path(self.output_path.get())
        suffix = f".{self.output_format.get()}"
        if path.suffix.lower() != suffix:
            self.output_path.set(str(path.with_suffix(suffix)))

    def _update_command_preview(self) -> None:
        command = [
            "python main.py",
            self._quote(self.input_path.get()),
            "-o",
            self._quote(self.output_path.get()),
            "--format",
            self.output_format.get(),
            "-t",
            str(self.time_limit.get()),
            "--seed",
            str(self.seed.get()),
        ]
        if not self.use_sa.get():
            command.append("--no-sa")
        if not self.use_lns.get():
            command.append("--no-lns")
        self.command_preview.set(" ".join(command))

    def _copy_command(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(self.command_preview.get())
        self.status_text.set("Copied CLI command to clipboard.")

    def _open_input_file(self) -> None:
        self._open_path(Path(self.input_path.get()))

    def _open_output_file(self) -> None:
        path = Path(self.output_path.get())
        if not path.exists():
            messagebox.showinfo("Output missing", "Run the solver first or choose an existing output file.")
            return
        self._open_path(path)

    def _open_output_folder(self) -> None:
        folder = Path(self.output_path.get()).parent
        folder.mkdir(parents=True, exist_ok=True)
        self._open_path(folder)

    def _open_user_guide(self) -> None:
        guide = DOCS_DIR / "USER_GUIDE.md"
        if not guide.exists():
            messagebox.showinfo("Missing guide", "The user guide file was not found.")
            return
        self._open_path(guide)

    def _open_path(self, path: Path) -> None:
        try:
            os.startfile(path.resolve())
        except OSError as error:
            messagebox.showerror("Open error", str(error))

    def _show_help(self) -> None:
        messagebox.showinfo(
            "How to use",
            "1. Use the sample buttons or Browse to load a JSON, CSV, or TXT instance.\n"
            "2. Or click Create Custom Instance to type your own yard and blocks.\n"
            "3. Pick Fast, Balanced, or Competition settings.\n"
            "4. Choose JSON or TXT output.\n"
            "5. Click Run Solver.\n"
            "6. Use the time slider to inspect which blocks occupy the yard over time.",
        )

    def _clear_log(self) -> None:
        if self.log_text is None:
            return
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")
        self.status_text.set("Log cleared.")

    def _instance_summary(self, instance: Instance) -> str:
        horizon_start = min((block.start for block in instance.blocks), default=0)
        horizon_end = max((block.end for block in instance.blocks), default=0)
        rotatable = sum(1 for block in instance.blocks if block.rotatable)
        total_area = sum(block.area for block in instance.blocks)
        return (
            f"Loaded: {instance.name}\n"
            f"Yard: {instance.yard.width} x {instance.yard.height}\n"
            f"Blocks: {len(instance.blocks)}\n"
            f"Rotatable blocks: {rotatable}\n"
            f"Time horizon: {horizon_start} to {horizon_end}\n"
            f"Total block area: {total_area}\n"
            "Run the solver to generate placements."
        )

    def _solution_summary(self, solution: Solution, evaluation: Evaluation) -> str:
        return (
            f"Instance: {solution.instance.name}\n"
            f"Blocks: {len(solution.instance.blocks)}\n"
            f"Placed: {len(solution.placements)}\n"
            f"Unplaced: {len(evaluation.missing)}\n"
            f"Conflicts: {len(evaluation.conflicts)}\n"
            f"Out of bounds: {len(evaluation.out_of_bounds)}\n"
            f"Feasible: {evaluation.feasible}\n"
            f"Score: {evaluation.score:.2f}\n"
            f"Penalty: {evaluation.penalty:.2f}\n"
            f"Utilization: {evaluation.utilization:.4f}"
        )

    def _log(self, message: str) -> None:
        if self.log_text is None:
            return
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    @staticmethod
    def _quote(value: str) -> str:
        return f'"{value}"' if " " in value else value


class InstanceBuilder(tk.Toplevel):
    def __init__(self, parent: OptimizerGUI, on_saved) -> None:
        super().__init__(parent)
        self.title("Create Custom Instance")
        self.geometry("980x620")
        self.minsize(820, 540)
        self.transient(parent)

        self.on_saved = on_saved
        self.blocks: list[dict[str, object]] = []
        self.name_var = tk.StringVar(value="custom_instance")
        self.yard_width_var = tk.StringVar(value="20")
        self.yard_height_var = tk.StringVar(value="12")
        self.block_id_var = tk.StringVar(value="B01")
        self.width_var = tk.StringVar(value="6")
        self.height_var = tk.StringVar(value="4")
        self.start_var = tk.StringVar(value="0")
        self.end_var = tk.StringVar(value="4")
        self.deadline_var = tk.StringVar(value="4")
        self.ready_var = tk.StringVar(value="0")
        self.priority_var = tk.StringVar(value="1.0")
        self.rotatable_var = tk.BooleanVar(value=True)

        self._build_ui()

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        top = ttk.LabelFrame(self, text="Yard", padding=10)
        top.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 8))
        top.columnconfigure(1, weight=1)
        top.columnconfigure(3, weight=1)
        top.columnconfigure(5, weight=1)

        ttk.Label(top, text="Name").grid(row=0, column=0, sticky="w", padx=(0, 6))
        ttk.Entry(top, textvariable=self.name_var).grid(row=0, column=1, sticky="ew", padx=(0, 12))
        ttk.Label(top, text="Width").grid(row=0, column=2, sticky="w", padx=(0, 6))
        ttk.Entry(top, textvariable=self.yard_width_var, width=10).grid(row=0, column=3, sticky="ew", padx=(0, 12))
        ttk.Label(top, text="Height").grid(row=0, column=4, sticky="w", padx=(0, 6))
        ttk.Entry(top, textvariable=self.yard_height_var, width=10).grid(row=0, column=5, sticky="ew")

        form = ttk.LabelFrame(self, text="Block", padding=10)
        form.grid(row=1, column=0, sticky="ew", padx=12, pady=8)
        for column in range(10):
            form.columnconfigure(column, weight=1)

        fields = [
            ("ID", self.block_id_var),
            ("Width", self.width_var),
            ("Height", self.height_var),
            ("Start", self.start_var),
            ("End", self.end_var),
            ("Deadline", self.deadline_var),
            ("Ready", self.ready_var),
            ("Priority", self.priority_var),
        ]
        for column, (label, variable) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=0, column=column, sticky="w", padx=3)
            ttk.Entry(form, textvariable=variable, width=9).grid(row=1, column=column, sticky="ew", padx=3)

        ttk.Checkbutton(form, text="Rotatable", variable=self.rotatable_var).grid(row=1, column=8, sticky="w", padx=6)
        ttk.Button(form, text="Add / Update", command=self._add_or_update_block).grid(row=1, column=9, sticky="ew", padx=(6, 0))

        table_frame = ttk.Frame(self, padding=(12, 0, 12, 0))
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        columns = ("id", "width", "height", "start", "end", "deadline", "ready", "rotatable", "priority")
        self.block_table = ttk.Treeview(table_frame, columns=columns, show="headings")
        for column in columns:
            self.block_table.heading(column, text=column.upper())
            self.block_table.column(column, width=95 if column == "id" else 80, anchor="center")
        self.block_table.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.block_table.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.block_table.configure(yscrollcommand=scrollbar.set)
        self.block_table.bind("<<TreeviewSelect>>", lambda _event: self._load_selected_block())

        actions = ttk.Frame(self, padding=12)
        actions.grid(row=3, column=0, sticky="ew")
        for column in range(6):
            actions.columnconfigure(column, weight=1)
        ttk.Button(actions, text="Add Demo Blocks", command=self._add_demo_blocks).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ttk.Button(actions, text="New Block Fields", command=self._new_block_fields).grid(row=0, column=1, sticky="ew", padx=4)
        ttk.Button(actions, text="Delete Selected", command=self._delete_selected_block).grid(row=0, column=2, sticky="ew", padx=4)
        ttk.Button(actions, text="Clear All", command=self._clear_blocks).grid(row=0, column=3, sticky="ew", padx=4)
        ttk.Button(actions, text="Save and Load", command=self._save_and_load).grid(row=0, column=4, sticky="ew", padx=4)
        ttk.Button(actions, text="Cancel", command=self.destroy).grid(row=0, column=5, sticky="ew", padx=(4, 0))

    def _add_or_update_block(self) -> None:
        try:
            block = self._read_block_fields()
        except ValueError as error:
            messagebox.showerror("Invalid block", str(error), parent=self)
            return

        self.blocks = [item for item in self.blocks if item["id"] != block["id"]]
        self.blocks.append(block)
        self.blocks.sort(key=lambda item: str(item["id"]))
        self._refresh_table()
        self._new_block_fields()

    def _read_block_fields(self) -> dict[str, object]:
        block_id = self.block_id_var.get().strip()
        if not block_id:
            raise ValueError("Block ID is required.")

        width = self._positive_int(self.width_var.get(), "Width")
        height = self._positive_int(self.height_var.get(), "Height")
        start = self._nonnegative_int(self.start_var.get(), "Start")
        end = self._positive_int(self.end_var.get(), "End")
        if end <= start:
            raise ValueError("End must be greater than start.")

        deadline_text = self.deadline_var.get().strip()
        ready_text = self.ready_var.get().strip()
        deadline = self._positive_int(deadline_text, "Deadline") if deadline_text else end
        ready = self._nonnegative_int(ready_text, "Ready") if ready_text else start
        priority = self._positive_float(self.priority_var.get(), "Priority")

        return {
            "id": block_id,
            "width": width,
            "height": height,
            "start": start,
            "end": end,
            "deadline": deadline,
            "ready": ready,
            "rotatable": bool(self.rotatable_var.get()),
            "priority": priority,
        }

    def _refresh_table(self) -> None:
        for item in self.block_table.get_children():
            self.block_table.delete(item)
        for block in self.blocks:
            self.block_table.insert(
                "",
                "end",
                iid=str(block["id"]),
                values=(
                    block["id"],
                    block["width"],
                    block["height"],
                    block["start"],
                    block["end"],
                    block["deadline"],
                    block["ready"],
                    "yes" if block["rotatable"] else "no",
                    block["priority"],
                ),
            )

    def _load_selected_block(self) -> None:
        selection = self.block_table.selection()
        if not selection:
            return
        block_id = selection[0]
        block = next((item for item in self.blocks if item["id"] == block_id), None)
        if block is None:
            return
        self.block_id_var.set(str(block["id"]))
        self.width_var.set(str(block["width"]))
        self.height_var.set(str(block["height"]))
        self.start_var.set(str(block["start"]))
        self.end_var.set(str(block["end"]))
        self.deadline_var.set(str(block["deadline"]))
        self.ready_var.set(str(block["ready"]))
        self.rotatable_var.set(bool(block["rotatable"]))
        self.priority_var.set(str(block["priority"]))

    def _delete_selected_block(self) -> None:
        selection = self.block_table.selection()
        if not selection:
            return
        selected_ids = set(selection)
        self.blocks = [block for block in self.blocks if block["id"] not in selected_ids]
        self._refresh_table()

    def _clear_blocks(self) -> None:
        self.blocks.clear()
        self._refresh_table()

    def _new_block_fields(self) -> None:
        next_id = f"B{len(self.blocks) + 1:02d}"
        self.block_id_var.set(next_id)
        self.width_var.set("5")
        self.height_var.set("4")
        self.start_var.set("0")
        self.end_var.set("4")
        self.deadline_var.set("4")
        self.ready_var.set("0")
        self.priority_var.set("1.0")
        self.rotatable_var.set(True)

    def _add_demo_blocks(self) -> None:
        self.blocks = [
            {"id": "B01", "width": 8, "height": 4, "start": 0, "end": 4, "deadline": 4, "ready": 0, "rotatable": True, "priority": 1.2},
            {"id": "B02", "width": 6, "height": 5, "start": 1, "end": 5, "deadline": 5, "ready": 1, "rotatable": True, "priority": 1.0},
            {"id": "B03", "width": 5, "height": 4, "start": 4, "end": 8, "deadline": 8, "ready": 4, "rotatable": True, "priority": 1.1},
        ]
        self._refresh_table()
        self._new_block_fields()

    def _save_and_load(self) -> None:
        try:
            yard_width = self._positive_int(self.yard_width_var.get(), "Yard width")
            yard_height = self._positive_int(self.yard_height_var.get(), "Yard height")
        except ValueError as error:
            messagebox.showerror("Invalid yard", str(error), parent=self)
            return

        if not self.blocks:
            messagebox.showerror("No blocks", "Add at least one block.", parent=self)
            return

        default_name = self.name_var.get().strip() or "custom_instance"
        selected = filedialog.asksaveasfilename(
            parent=self,
            title="Save custom instance",
            initialdir=CUSTOM_INSTANCES_DIR,
            initialfile=f"{default_name}.json",
            defaultextension=".json",
            filetypes=[("JSON instance", "*.json")],
        )
        if not selected:
            return

        CUSTOM_INSTANCES_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            "name": default_name,
            "yard": {"width": yard_width, "height": yard_height},
            "blocks": self.blocks,
        }
        path = Path(selected)
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        validate_or_raise(parse_instance(path))
        self.on_saved(path)
        self.destroy()

    @staticmethod
    def _positive_int(value: str, label: str) -> int:
        try:
            parsed = int(value)
        except ValueError as exc:
            raise ValueError(f"{label} must be an integer.") from exc
        if parsed <= 0:
            raise ValueError(f"{label} must be greater than zero.")
        return parsed

    @staticmethod
    def _nonnegative_int(value: str, label: str) -> int:
        try:
            parsed = int(value)
        except ValueError as exc:
            raise ValueError(f"{label} must be an integer.") from exc
        if parsed < 0:
            raise ValueError(f"{label} must be zero or greater.")
        return parsed

    @staticmethod
    def _positive_float(value: str, label: str) -> float:
        try:
            parsed = float(value)
        except ValueError as exc:
            raise ValueError(f"{label} must be a number.") from exc
        if parsed <= 0:
            raise ValueError(f"{label} must be greater than zero.")
        return parsed


PALETTE = [
    "#bbf7d0",
    "#a7f3d0",
    "#bae6fd",
    "#fde68a",
    "#fecaca",
    "#ddd6fe",
    "#fed7aa",
    "#c7d2fe",
]


def main() -> int:
    app = OptimizerGUI()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
