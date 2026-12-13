from tkinter import messagebox

import customtkinter as ctk

from ui import theme


def show_error(parent, error):
    messagebox.showerror('DormHub', str(error), parent=parent)


class DataPage(ctk.CTkScrollableFrame):
    page_size = 20

    def __init__(self, master, user):
        super().__init__(master, fg_color='transparent')
        self.user = user

    def run(self, action):
        def refresh():
            action()
            self.render()
            self._scroll_to_top()
        self.guard(refresh)

    def _scroll_to_top(self):
        try:
            self._parent_canvas.yview_moveto(0)
        except AttributeError:
            pass

    def guard(self, action):
        try:
            action()
        except (ValueError, RuntimeError, PermissionError) as error:
            show_error(self, error)

    def clear(self, title):
        for widget in self.winfo_children():
            widget.destroy()
        theme.page_title(self, title)
        ctk.CTkButton(self, text='Оновити', width=100,
                      command=lambda: self.run(lambda: None)).pack(anchor='e', padx=24, pady=4)

    def empty(self, text='Записів поки немає.'):
        ctk.CTkLabel(self, text=text, text_color=theme.MUTED).pack(anchor='w', padx=24, pady=12)

    def load_page(self, fetch, page, **filters):
        rows = fetch(limit=self.page_size, offset=page * self.page_size, **filters)
        if page and not rows:
            page = 0
            rows = fetch(limit=self.page_size, offset=0, **filters)
        return rows, page

    def render_pagination(self, rows, page, set_page):
        total_count = rows[0]['total_count'] if rows else 0
        page_count = max(1, (total_count + self.page_size - 1) // self.page_size)
        navigation = ctk.CTkFrame(self, fg_color='transparent')
        navigation.pack(fill='x', padx=24, pady=8)
        ctk.CTkButton(
            navigation, text='Назад', width=90,
            state='normal' if page else 'disabled',
            command=lambda: self.run(lambda: set_page(page - 1)),
        ).pack(side='left')
        ctk.CTkLabel(
            navigation, text=f'Сторінка {page + 1} з {page_count}', text_color=theme.MUTED,
        ).pack(side='left', padx=12)
        ctk.CTkButton(
            navigation, text='Далі', width=90,
            state='normal' if page + 1 < page_count else 'disabled',
            command=lambda: self.run(lambda: set_page(page + 1)),
        ).pack(side='left')


def label(parent, text, bold=False):
    ctk.CTkLabel(parent, text=text, font=theme.font(15 if bold else 13, bold),
                 wraplength=620, justify='left', anchor='w').pack(fill='x', padx=16, pady=5)


def button(parent, text, command):
    ctk.CTkButton(parent, text=text, command=command).pack(anchor='e', padx=16, pady=5)


class Form(ctk.CTkToplevel):
    """Поля: (ключ, підпис, початкове значення, список варіантів / 'text' / None)."""
    def __init__(self, parent, title, fields, on_save, on_saved=None):
        super().__init__(parent)
        self.title(title)
        self.geometry('540x620')
        self.minsize(440, 380)
        self.transient(parent.winfo_toplevel())
        self.fields = {}
        self.on_save = on_save
        self.on_saved = on_saved
        self.page = parent
        self.protocol("WM_DELETE_WINDOW", self.close)
        panel = ctk.CTkScrollableFrame(self)
        panel.pack(fill='both', expand=True, padx=12, pady=12)
        for key, caption, value, options in fields:
            label(panel, caption)
            value = '' if value is None else str(value)
            if isinstance(options, list):
                widget = ctk.CTkOptionMenu(panel, values=options or ['Немає варіантів'])
                widget.set(value if value else (options[0] if options else 'Немає варіантів'))
            elif options == 'text':
                widget = ctk.CTkTextbox(panel, height=110)
                widget.insert('1.0', value)
            else:
                widget = ctk.CTkEntry(panel)
                widget.insert(0, value)
            widget.pack(fill='x', padx=16, pady=(0, 8))
            self.fields[key] = widget
        actions = ctk.CTkFrame(self, fg_color='transparent')
        actions.pack(fill='x', padx=12, pady=12)
        ctk.CTkButton(actions, text='Скасувати', command=self.close).pack(
            side='right', padx=(8, 0)
        )
        ctk.CTkButton(actions, text='Зберегти', command=self.save).pack(side='right')
        self.after(100, self.grab_set)

    def close(self):
        if self.grab_current() == self:
            self.grab_release()
        self.destroy()

    def save(self):
        values = {key: (w.get('1.0', 'end').strip() if isinstance(w, ctk.CTkTextbox) else w.get().strip())
                  for key, w in self.fields.items()}
        try:
            self.on_save(values)
        except (ValueError, RuntimeError, PermissionError) as error:
            show_error(self, error)
            return
        self.close()
        if self.on_saved:
            try:
                self.on_saved()
            except (ValueError, RuntimeError, PermissionError) as error:
                show_error(self.page, error)
