import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import pyautogui
    pyautogui.FAILSAFE = True
except ImportError:
    pyautogui = None

try:
    import keyboard
except ImportError:
    keyboard = None

try:
    import pygetwindow as gw
except ImportError:
    gw = None


class AutoClickerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("L2 AutoClicker & Auto F1-F12")
        self.root.geometry("460x620")
        self.root.resizable(False, False)

        self.activo = False
        self.cerrando = False
        self.worker_thread = None

        # Variables de configuración
        self.click_enabled = tk.BooleanVar(value=True)
        self.click_interval = tk.StringVar(value="1.0")
        self.click_button = tk.StringVar(value="left")

        self.f_vars = {}
        for i in range(1, 13):
            key = f"f{i}"
            self.f_vars[key] = {
                "enabled": tk.BooleanVar(value=(i in (1, 2))),
                "interval": tk.StringVar(value="2.0" if i == 2 else "5.0"),
            }

        self.window_var = tk.StringVar(value="(Ventana actual)")
        self.status_var = tk.StringVar(value="Estado: PAUSADO")

        self._build_ui()
        self._refresh_windows()
        self._setup_hotkeys()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        # Selector de ventana
        win_frame = ttk.LabelFrame(self.root, text="Ventana objetivo (opcional)")
        win_frame.pack(fill="x", **pad)

        self.win_combo = ttk.Combobox(
            win_frame, textvariable=self.window_var, state="readonly", width=40
        )
        self.win_combo.pack(side="left", padx=8, pady=8, fill="x", expand=True)

        ttk.Button(win_frame, text="Actualizar", command=self._refresh_windows).pack(
            side="right", padx=8, pady=8
        )

        # Configuración de Click
        click_frame = ttk.LabelFrame(self.root, text="Auto Click")
        click_frame.pack(fill="x", **pad)

        ttk.Checkbutton(
            click_frame, text="Activar click", variable=self.click_enabled
        ).pack(side="left", padx=8, pady=8)

        ttk.Label(click_frame, text="Botón:").pack(side="left", padx=(10, 2))
        ttk.Combobox(
            click_frame,
            textvariable=self.click_button,
            values=("left", "right"),
            state="readonly",
            width=7,
        ).pack(side="left", padx=2)

        ttk.Label(click_frame, text="Cada (s):").pack(side="left", padx=(10, 2))
        ttk.Entry(click_frame, textvariable=self.click_interval, width=7).pack(
            side="left", padx=2
        )

        # Configuración de F1 a F12
        keys_frame = ttk.LabelFrame(self.root, text="Teclas F1 - F12 (intervalo en segundos)")
        keys_frame.pack(fill="both", expand=True, **pad)

        for i in range(1, 13):
            key = f"f{i}"
            row = (i - 1) // 2
            col = ((i - 1) % 2) * 3

            ttk.Checkbutton(
                keys_frame,
                text=key.upper(),
                variable=self.f_vars[key]["enabled"],
                width=5,
            ).grid(row=row, column=col, padx=(14, 2), pady=6, sticky="w")

            ttk.Entry(
                keys_frame,
                textvariable=self.f_vars[key]["interval"],
                width=8,
            ).grid(row=row, column=col + 1, padx=2, pady=6, sticky="w")

            ttk.Label(keys_frame, text="s").grid(
                row=row, column=col + 2, padx=(0, 14), pady=6, sticky="w"
            )

        # Controles principales
        ctrl_frame = ttk.Frame(self.root)
        ctrl_frame.pack(fill="x", padx=10, pady=(4, 2))

        self.toggle_btn = ttk.Button(
            ctrl_frame, text="Iniciar (Insert)", command=self.toggle
        )
        self.toggle_btn.pack(side="left", fill="x", expand=True, padx=(0, 5), ipady=6)

        ttk.Button(ctrl_frame, text="Salir (Esc)", command=self.on_close).pack(
            side="right", padx=(5, 0), ipady=6
        )

        # Estado
        status_label = ttk.Label(
            self.root, textvariable=self.status_var, anchor="center", font=("TkDefaultFont", 10, "bold")
        )
        status_label.pack(fill="x", padx=10, pady=(6, 4))

        # Aviso de librerías faltantes
        missing = []
        if pyautogui is None:
            missing.append("pyautogui")
        if keyboard is None:
            missing.append("keyboard")
        if gw is None:
            missing.append("pygetwindow")

        if missing:
            info = "Opcional/faltante: pip install " + " ".join(missing)
            ttk.Label(self.root, text=info, foreground="#666666", anchor="center").pack(
                fill="x", padx=10, pady=(0, 8)
            )

    def _refresh_windows(self):
        titles = ["(Ventana actual)"]
        if gw is not None:
            try:
                for w in gw.getAllWindows():
                    t = (w.title or "").strip()
                    if t and t != self.root.title() and t not in titles:
                        titles.append(t)
            except Exception:
                pass
        self.win_combo["values"] = titles
        if self.window_var.get() not in titles:
            self.window_var.set("(Ventana actual)")

    def _setup_hotkeys(self):
        if keyboard is None:
            return
        try:
            keyboard.add_hotkey("insert", lambda: self.root.after(0, self.toggle))
            keyboard.add_hotkey("esc", lambda: self.root.after(0, self.on_close))
        except Exception:
            pass

    def _parse_config(self):
        click_cfg = None
        if self.click_enabled.get():
            val = float(self.click_interval.get().replace(",", "."))
            if val <= 0:
                raise ValueError("El intervalo del click debe ser mayor que 0.")
            click_cfg = (val, self.click_button.get())

        keys_cfg = {}
        for key, vars_dict in self.f_vars.items():
            if vars_dict["enabled"].get():
                val = float(vars_dict["interval"].get().replace(",", "."))
                if val <= 0:
                    raise ValueError(f"El intervalo de {key.upper()} debe ser mayor que 0.")
                keys_cfg[key] = val

        return click_cfg, keys_cfg

    def _focus_target_window(self):
        target = self.window_var.get()
        if target == "(Ventana actual)" or gw is None:
            return
        try:
            matches = gw.getWindowsWithTitle(target)
            if matches:
                win = matches[0]
                if not win.isActive:
                    win.activate()
        except Exception:
            pass

    def toggle(self):
        if self.cerrando:
            return

        if not self.activo:
            if pyautogui is None:
                messagebox.showerror(
                    "Falta dependencia",
                    "Instala pyautogui primero:\npip install pyautogui keyboard pygetwindow",
                )
                return
            try:
                click_cfg, keys_cfg = self._parse_config()
            except ValueError as e:
                messagebox.showerror("Configuración inválida", str(e))
                return

            if click_cfg is None and not keys_cfg:
                messagebox.showwarning(
                    "Nada seleccionado", "Activa el click o al menos una tecla F."
                )
                return

            self.activo = True
            self.status_var.set("Estado: ACTIVO")
            self.toggle_btn.config(text="Pausar (Insert)")
            self.worker_thread = threading.Thread(
                target=self._run_loop, args=(click_cfg, keys_cfg), daemon=True
            )
            self.worker_thread.start()
        else:
            self.activo = False
            self.status_var.set("Estado: PAUSADO")
            self.toggle_btn.config(text="Iniciar (Insert)")

    def _run_loop(self, click_cfg, keys_cfg):
        ahora = time.monotonic()
        proximo_click = ahora
        proximas_teclas = {k: ahora for k in keys_cfg}

        while self.activo and not self.cerrando:
            ahora = time.monotonic()
            hizo_algo = False

            if click_cfg is not None and ahora >= proximo_click:
                intervalo, boton = click_cfg
                self._focus_target_window()
                pyautogui.click(button=boton)
                proximo_click = ahora + intervalo
                hizo_algo = True

            for tecla, intervalo in keys_cfg.items():
                if not self.activo or self.cerrando:
                    break
                if ahora >= proximas_teclas[tecla]:
                    if not hizo_algo:
                        self._focus_target_window()
                        hizo_algo = True
                    pyautogui.press(tecla)
                    proximas_teclas[tecla] = ahora + intervalo

            time.sleep(0.05)

    def on_close(self):
        self.cerrando = True
        self.activo = False
        if keyboard is not None:
            try:
                keyboard.unhook_all_hotkeys()
            except Exception:
                pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = AutoClickerApp(root)
    root.mainloop()
