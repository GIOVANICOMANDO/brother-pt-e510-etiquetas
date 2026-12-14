from __future__ import annotations

import re
import sys
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from xml.etree import ElementTree as ET

from label_data import LabelEntry, format_txt, validate_entries
from lbx_writer import generate_lbx
from pdf_reader import extract_pdf_text


class LabelApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Etiquetas Brother PT-E510")
        self.root.geometry("1120x760")
        self.root.minsize(860, 600)

        self.pdf_path = ""
        self.template_path = ""
        self.output_dir = ""
        sample_model = Path(
            getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
        ) / "modelo_exemplo.lbx"
        if sample_model.is_file():
            self.template_path = str(sample_model)
        self.pdf_warnings: list[str] = []
        self.reviewed = tk.BooleanVar(value=False)
        self.quadro_name = tk.StringVar(value="QUADRO")

        self._build_ui()

    def _build_ui(self) -> None:
        files = ttk.LabelFrame(self.root, text="Arquivos")
        files.pack(fill="x", padx=10, pady=(10, 5))
        ttk.Button(files, text="Selecionar PDF", command=self._select_pdf).grid(
            row=0, column=0, padx=5, pady=5, sticky="w"
        )
        self.pdf_status = ttk.Label(files, text="Nenhum PDF selecionado")
        self.pdf_status.grid(row=0, column=1, sticky="w")
        ttk.Button(files, text="Selecionar modelo .LBX", command=self._select_template).grid(
            row=1, column=0, padx=5, pady=5, sticky="w"
        )
        self.template_status = ttk.Label(files, text="Nenhum modelo selecionado")
        self.template_status.grid(row=1, column=1, sticky="w")
        if self.template_path:
            self.template_status.configure(text=f"{Path(self.template_path).name} (modelo incluído)")
        ttk.Button(files, text="Carregar TXT", command=self._load_txt).grid(
            row=2, column=0, padx=5, pady=5, sticky="w"
        )
        self.txt_status = ttk.Label(files, text="TXT opcional")
        self.txt_status.grid(row=2, column=1, sticky="w")
        files.columnconfigure(1, weight=1)

        source = ttk.LabelFrame(
            self.root, text="Texto extraído do PDF (referência; confira antes de usar)"
        )
        source.pack(fill="x", padx=10, pady=5)
        self.pdf_text = tk.Text(source, height=7, wrap="word")
        scroll = ttk.Scrollbar(source, command=self.pdf_text.yview)
        self.pdf_text.configure(yscrollcommand=scroll.set)
        self.pdf_text.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        scroll.pack(side="right", fill="y", pady=5)

        data = ttk.LabelFrame(self.root, text="Etiquetas por trilho")
        data.pack(fill="both", expand=True, padx=10, pady=5)
        columns = ("rail", "kind", "modules", "upper", "lower")
        self.tree = ttk.Treeview(data, columns=columns, show="headings", selectmode="extended")
        titles = {
            "rail": "TRILHO",
            "kind": "TIPO",
            "modules": "MÓDULOS",
            "upper": "TEXTO SUPERIOR",
            "lower": "TEXTO INFERIOR",
        }
        widths = {"rail": 70, "kind": 100, "modules": 85, "upper": 420, "lower": 340}
        for column in columns:
            self.tree.heading(column, text=titles[column])
            self.tree.column(column, width=widths[column], minwidth=60)
        self.tree.pack(fill="both", expand=True, side="left", padx=5, pady=5)
        tree_scroll = ttk.Scrollbar(data, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        tree_scroll.pack(side="right", fill="y", pady=5)
        self.tree.bind("<Double-1>", self._edit_cell)

        row_actions = ttk.Frame(self.root)
        row_actions.pack(fill="x", padx=10, pady=2)
        ttk.Button(row_actions, text="Adicionar etiqueta", command=self._add_label).pack(
            side="left", padx=(0, 5)
        )
        ttk.Button(row_actions, text="Adicionar espaço", command=self._add_space).pack(
            side="left", padx=5
        )
        ttk.Button(row_actions, text="Remover selecionada(s)", command=self._remove_rows).pack(
            side="left", padx=5
        )

        output = ttk.LabelFrame(self.root, text="Saída")
        output.pack(fill="x", padx=10, pady=5)
        ttk.Label(output, text="Nome do quadro:").grid(row=0, column=0, padx=5, pady=5)
        ttk.Entry(output, textvariable=self.quadro_name, width=28).grid(
            row=0, column=1, padx=5, pady=5, sticky="w"
        )
        ttk.Button(output, text="Escolher pasta", command=self._select_output).grid(
            row=0, column=2, padx=5, pady=5
        )
        self.output_status = ttk.Label(output, text="Nenhuma pasta selecionada")
        self.output_status.grid(row=0, column=3, sticky="w")
        output.columnconfigure(3, weight=1)
        ttk.Checkbutton(
            self.root,
            text="Revisei e confirmei os dados acima.",
            variable=self.reviewed,
        ).pack(anchor="w", padx=12, pady=3)
        ttk.Button(
            self.root, text="Gerar etiquetas", command=self._generate, style="Accent.TButton"
        ).pack(anchor="e", padx=12, pady=(2, 10))

        self.status = ttk.Label(self.root, text="Pronto. Dados do PDF nunca são usados sem revisão.")
        self.status.pack(fill="x", padx=12, pady=(0, 8))

    def _select_pdf(self) -> None:
        path = filedialog.askopenfilename(
            title="Selecionar diagrama PDF",
            filetypes=(("Arquivos PDF", "*.pdf"), ("Todos os arquivos", "*.*")),
        )
        if not path:
            return
        try:
            text, warnings = extract_pdf_text(path)
        except RuntimeError as exc:
            messagebox.showerror("Erro ao ler PDF", str(exc))
            return
        self.pdf_path = path
        self.pdf_warnings = warnings
        self.pdf_status.configure(text=Path(path).name)
        self.pdf_text.delete("1.0", "end")
        self.pdf_text.insert("1.0", text or "Nenhum texto extraível.")
        self.reviewed.set(False)
        if warnings:
            messagebox.showwarning("Revisão do PDF", "\n\n".join(warnings))

    def _select_template(self) -> None:
        path = filedialog.askopenfilename(
            title="Selecionar modelo Brother",
            filetypes=(("Brother P-touch", "*.lbx"), ("Todos os arquivos", "*.*")),
        )
        if not path:
            return
        try:
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
                if names.count("label.xml") != 1 or names.count("prop.xml") != 1:
                    raise ValueError("O ZIP precisa ter label.xml e prop.xml na raiz.")
                ET.fromstring(archive.read("label.xml"))
                ET.fromstring(archive.read("prop.xml"))
        except (OSError, zipfile.BadZipFile, ET.ParseError, ValueError) as exc:
            messagebox.showerror("Modelo inválido", f"Não foi possível validar o .LBX:\n{exc}")
            return
        self.template_path = path
        self.template_status.configure(text=Path(path).name)

    def _load_txt(self) -> None:
        path = filedialog.askopenfilename(
            title="Carregar identificações",
            filetypes=(("Arquivos TXT", "*.txt"), ("Todos os arquivos", "*.*")),
        )
        if not path:
            return
        try:
            from label_data import parse_txt

            entries = parse_txt(path)
        except (OSError, UnicodeError, ValueError) as exc:
            messagebox.showerror("TXT inválido", str(exc))
            return
        self._replace_rows(entries)
        self.txt_status.configure(text=Path(path).name)
        self.reviewed.set(False)
        self.status.configure(text=f"{len(entries)} etiqueta(s) carregada(s); revise os dados.")

    def _select_output(self) -> None:
        path = filedialog.askdirectory(title="Escolher pasta de saída")
        if path:
            self.output_dir = path
            self.output_status.configure(text=path)

    def _replace_rows(self, entries: list[LabelEntry]) -> None:
        self.tree.delete(*self.tree.get_children())
        for entry in entries:
            self.tree.insert(
                "", "end",
                values=(entry.rail, entry.kind, entry.modules, entry.upper, entry.lower),
            )

    def _add_label(self) -> None:
        rail = self._last_rail()
        self.tree.insert("", "end", values=(rail, "DESC", 1, "", ""))
        self.reviewed.set(False)

    def _add_space(self) -> None:
        rail = self._last_rail()
        self.tree.insert("", "end", values=(rail, "ESPACO", 1, "", ""))
        self.reviewed.set(False)

    def _last_rail(self) -> int:
        items = self.tree.get_children()
        if items:
            try:
                return int(self.tree.item(items[-1], "values")[0])
            except (TypeError, ValueError):
                pass
        return 1

    def _remove_rows(self) -> None:
        for item in self.tree.selection():
            self.tree.delete(item)
        self.reviewed.set(False)

    def _edit_cell(self, event: tk.Event) -> None:
        item = self.tree.identify_row(event.y)
        column_id = self.tree.identify_column(event.x)
        if not item or not column_id:
            return
        column_index = int(column_id[1:]) - 1
        column_name = self.tree["columns"][column_index]
        box = self.tree.bbox(item, column_id)
        if not box:
            return
        x, y, width, height = box
        current = self.tree.set(item, column_name)
        editor = ttk.Entry(self.tree)
        editor.insert(0, current)
        editor.select_range(0, "end")
        editor.place(x=x, y=y, width=width, height=height)
        editor.focus_set()

        def finish(_: tk.Event | None = None) -> None:
            if not editor.winfo_exists():
                return
            value = editor.get()
            editor.destroy()
            if column_name in {"kind"}:
                value = value.upper().strip()
            self.tree.set(item, column_name, value)
            self.reviewed.set(False)

        editor.bind("<Return>", finish)
        editor.bind("<Escape>", lambda _: editor.destroy())
        editor.bind("<FocusOut>", finish)

    def _entries(self) -> list[LabelEntry]:
        entries: list[LabelEntry] = []
        for index, item in enumerate(self.tree.get_children(), start=1):
            rail, kind, modules, upper, lower = self.tree.item(item, "values")
            try:
                entries.append(
                    LabelEntry(int(rail), str(kind).strip().upper(), int(modules), str(upper), str(lower))
                )
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Linha da tabela {index}: trilho e módulos devem ser números inteiros."
                ) from exc
        errors = validate_entries(entries)
        if errors:
            raise ValueError("\n".join(errors))
        return entries

    def _generate(self) -> None:
        if not self.template_path:
            messagebox.showerror("Falta o modelo", "Selecione um arquivo .LBX de exemplo.")
            return
        if not self.output_dir:
            messagebox.showerror("Falta a pasta", "Escolha a pasta de saída.")
            return
        if not self.reviewed.get():
            messagebox.showwarning(
                "Confirme a revisão", "Marque a caixa de confirmação após revisar os dados."
            )
            return
        try:
            entries = self._entries()
        except ValueError as exc:
            messagebox.showerror("Dados inválidos", str(exc))
            return

        quadro = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", self.quadro_name.get().strip()).rstrip(". ")
        if not quadro:
            messagebox.showerror("Nome inválido", "Informe um nome válido para o quadro.")
            return

        rails = sorted({entry.rail for entry in entries})
        outputs: dict[str, bytes] = {}
        warnings = list(self.pdf_warnings)
        try:
            for rail in rails:
                content, generation_warnings = generate_lbx(self.template_path, entries, rail)
                outputs[f"{quadro}_trilho_{rail}.lbx"] = content
                warnings.extend(generation_warnings)
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            messagebox.showerror("Erro ao gerar", str(exc))
            return

        if warnings and not messagebox.askyesno(
            "Avisos para revisão",
            "Confira estes avisos antes de prosseguir:\n\n"
            + "\n".join(f"- {warning}" for warning in warnings[:20])
            + ("\n\nHá outros avisos no relatório." if len(warnings) > 20 else "")
            + "\n\nDeseja continuar mesmo assim?",
        ):
            return

        report_name = f"{quadro}_relatorio.txt"
        output_paths = [Path(self.output_dir) / name for name in (*outputs, report_name)]
        existing = [path.name for path in output_paths if path.exists()]
        if existing and not messagebox.askyesno(
            "Confirmar substituição",
            "Os seguintes arquivos já existem:\n"
            + "\n".join(existing)
            + "\n\nDeseja substituí-los?",
        ):
            return

        report = [
            f"Quadro: {quadro}",
            f"Modelo .LBX: {self.template_path}",
            f"PDF: {self.pdf_path or 'não informado'}",
            "",
            "Dados utilizados:",
            format_txt(entries),
            "",
            "Avisos:",
            *(warnings or ["Nenhum aviso."]),
            "",
            "Validação: label.xml e prop.xml foram analisados e validados como XML.",
            "Compatibilidade de abertura no Brother P-touch Editor não foi testada automaticamente.",
        ]
        try:
            for name, content in outputs.items():
                (Path(self.output_dir) / name).write_bytes(content)
            (Path(self.output_dir) / report_name).write_text(
                "\n".join(report) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            messagebox.showerror("Erro ao salvar", f"Não foi possível salvar os arquivos:\n{exc}")
            return

        self.status.configure(text=f"{len(outputs)} arquivo(s) .LBX e relatório gerados.")
        messagebox.showinfo(
            "Geração concluída",
            f"Arquivos salvos em:\n{self.output_dir}\n\n"
            "A abertura no P-touch Editor deve ser confirmada manualmente.",
        )


def main() -> None:
    root = tk.Tk()
    try:
        ttk.Style(root).theme_use("vista")
    except tk.TclError:
        pass
    LabelApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
