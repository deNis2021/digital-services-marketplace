import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext

from blockchain import Backend


def friendly(err):
    s = str(err)
    if "revert" in s.lower() and "'" in s:
        return s
    return s


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Digital Services Marketplace")
        self.geometry("820x640")
        self.backend = None
        self._build_connection()
        self._build_tabs()
        self._set_enabled(False)

    def _build_connection(self):
        f = ttk.LabelFrame(self, text="Connection & account")
        f.pack(fill="x", padx=8, pady=6)

        ttk.Label(f, text="RPC URL:").grid(row=0, column=0, sticky="w", padx=4, pady=2)
        self.rpc = ttk.Entry(f, width=34)
        self.rpc.insert(0, "http://127.0.0.1:8545")
        self.rpc.grid(row=0, column=1, padx=4)

        ttk.Label(f, text="Private key:").grid(row=1, column=0, sticky="w", padx=4, pady=2)
        self.key = ttk.Entry(f, width=70, show="*")
        self.key.grid(row=1, column=1, columnspan=3, padx=4, sticky="w")
        ttk.Button(f, text="Connect / Load account", command=self.connect).grid(row=0, column=2, padx=4)
        ttk.Button(f, text="Log out", command=self.logout).grid(row=0, column=3, padx=4)

        self.acc_label = ttk.Label(f, text="Not connected")
        self.acc_label.grid(row=2, column=0, columnspan=4, sticky="w", padx=4, pady=3)

    def connect(self):
        try:
            self.backend = Backend(self.rpc.get().strip())
            addr = self.backend.load_key(self.key.get())
        except Exception as e:
            self.backend = None
            messagebox.showerror("Connection error", friendly(e))
            return
        finally:
            self.key.delete(0, "end")  
        self.refresh_account()
        self._set_enabled(True)
        self.log(f"Account loaded: {addr}")

    def logout(self):
        if self.backend:
            self.backend.logout()
        self.backend = None
        self.key.delete(0, "end")
        self.acc_label.config(text="Not connected")
        self._set_enabled(False)

    def refresh_account(self):
        if not self.backend or not self.backend.address:
            return
        role = " (contract owner)" if self.backend.is_owner() else ""
        self.acc_label.config(
            text=f"{self.backend.address}{role} | Balance: {self.backend.balance_eth():.4f} ETH")

    def _build_tabs(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=4)
        self.actionable = []

        t = ttk.Frame(self.nb); self.nb.add(t, text="Client")
        self.provider_e = self._field(t, 0, "Provider address:", 52)
        self.desc_e = self._field(t, 1, "Description:", 52)
        self.price_e = self._field(t, 2, "Price (ETH):", 15)
        self.dur_e = self._field(t, 3, "Duration (seconds):", 15, "86400")
        self._btn(t, 4, 0, "Create order", self.do_create)
        self.client_id = self._field(t, 5, "Order ID:", 10)
        self._btn(t, 6, 0, "Pay order", lambda: self.order_action("pay_order"))
        self._btn(t, 6, 1, "Cancel (unpaid)", lambda: self.order_action("cancel_order"))
        self._btn(t, 7, 0, "Confirm delivery", lambda: self.order_action("confirm_delivery"))
        self._btn(t, 7, 1, "Refund (after deadline)", lambda: self.order_action("refund_order"))
        self._btn(t, 8, 0, "Open dispute", lambda: self.order_action("open_dispute"))

        t = ttk.Frame(self.nb); self.nb.add(t, text="Provider")
        self.prov_id = self._field(t, 0, "Order ID:", 10)
        self._btn(t, 1, 0, "Mark delivered", lambda: self.order_action("mark_delivered", self.prov_id))
        self._btn(t, 1, 1, "Refund client", lambda: self.order_action("refund_order", self.prov_id))
        self._btn(t, 2, 0, "Open dispute", lambda: self.order_action("open_dispute", self.prov_id))

        t = ttk.Frame(self.nb); self.nb.add(t, text="Orders")
        self.view_id = self._field(t, 0, "Order ID:", 10)
        self._btn(t, 0, 2, "Show order + escrow", self.show_order)
        self._btn(t, 1, 0, "List my orders", self.list_orders)

        t = ttk.Frame(self.nb); self.nb.add(t, text="Owner / Payouts")
        self.adm_id = self._field(t, 0, "Disputed order ID:", 10)
        self._btn(t, 1, 0, "Resolve: pay provider", lambda: self.resolve(True))
        self._btn(t, 1, 1, "Resolve: refund client", lambda: self.resolve(False))
        self.fee_e = self._field(t, 2, "New fee (bps):", 10)
        self._btn(t, 2, 2, "Set fee", self.set_fee)
        self.wd_e = self._field(t, 3, "Withdraw fees to:", 52)
        self._btn(t, 4, 0, "Withdraw fees", self.withdraw)
        self._btn(t, 4, 1, "Payout info", self.payout_info)

        self.out = scrolledtext.ScrolledText(self, height=11, state="disabled")
        self.out.pack(fill="both", expand=False, padx=8, pady=6)

    def _field(self, parent, row, label, width, default=""):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=6, pady=4)
        e = ttk.Entry(parent, width=width)
        e.insert(0, default)
        e.grid(row=row, column=1, sticky="w", padx=6)
        return e

    def _btn(self, parent, row, col, text, cmd):
        b = ttk.Button(parent, text=text, command=cmd)
        b.grid(row=row, column=col, sticky="w", padx=6, pady=4)
        self.actionable.append(b)
        return b

    def _set_enabled(self, on):
        for b in self.actionable:
            b.config(state="normal" if on else "disabled")

    def log(self, msg):
        self.out.config(state="normal")
        self.out.insert("end", msg + "\n")
        self.out.see("end")
        self.out.config(state="disabled")

    def run(self, label, fn):
        try:
            result = fn()
            self.log(f"OK: {label}" + (f" -> {result}" if result is not None else ""))
            self.refresh_account()
        except Exception as e:
            self.log(f"ERROR: {label}: {friendly(e)}")
            messagebox.showerror("Transaction failed", friendly(e))

    def do_create(self):
        self.run("create order", lambda: "order id " + str(self.backend.create_order(
            self.provider_e.get().strip(), self.desc_e.get(),
            self.price_e.get().strip(), self.dur_e.get().strip())))

    def order_action(self, method, id_entry=None):
        oid = (id_entry or self.client_id).get().strip()
        self.run(f"{method} #{oid}", lambda: (getattr(self.backend, method)(oid), "tx confirmed")[1])

    def show_order(self):
        def f():
            oid = self.view_id.get().strip()
            o = self.backend.get_order(oid)
            e = self.backend.escrow(oid)
            lines = [f"  {k}: {v}" for k, v in o.items()]
            lines += [f"  escrow.{k}: {v}" for k, v in e.items()]
            self.log("Order #" + oid + "\n" + "\n".join(lines))
        self._safe(f)

    def list_orders(self):
        def f():
            for oid in self.backend.my_orders():
                o = self.backend.get_order(oid)
                self.log(f"#{oid} {o['status']:<10} {o['price_eth']} ETH  {o['description']}")
        self._safe(f)

    def resolve(self, pay):
        oid = self.adm_id.get().strip()
        self.run(f"resolve #{oid}", lambda: (self.backend.resolve_dispute(oid, pay), "tx confirmed")[1])

    def set_fee(self):
        self.run("set fee", lambda: (self.backend.set_fee(self.fee_e.get().strip()), "tx confirmed")[1])

    def withdraw(self):
        self.run("withdraw fees", lambda: (self.backend.withdraw_fees(self.wd_e.get().strip()), "tx confirmed")[1])

    def payout_info(self):
        self._safe(lambda: self.log("Payout manager: " + str(self.backend.payout_info())))

    def _safe(self, fn):
        try:
            fn()
        except Exception as e:
            self.log(f"ERROR: {friendly(e)}")
            messagebox.showerror("Error", friendly(e))


if __name__ == "__main__":
    App().mainloop()
