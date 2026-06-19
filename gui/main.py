"""
BedVibe Mail Bridge — desktop GUI.

This process holds the destructive capability (via providers.active() -> core.execute,
lazily imported). Trash and Send run ONLY here, after a human clicks the visible final
button. The MCP bridge can only queue requests; it cannot reach this code.

All mail operations go through providers.active(), so adding a future connector needs no
change to these screens.
"""
import json
import sys
import time
import webbrowser
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import Qt, QThread, Signal  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QListWidget,
    QStackedWidget, QLabel, QPushButton, QLineEdit, QTextEdit, QTableWidget,
    QTableWidgetItem, QListWidgetItem, QMessageBox, QFileDialog, QDialog,
    QDialogButtonBox, QCheckBox, QPlainTextEdit, QFrame, QHeaderView,
)

from core import clients, config, db, providers, secure_store, telemetry, unsubscribe  # noqa: E402

db.init_db()
PROV = providers.active()
PKEY = PROV.meta.key


@contextmanager
def busy():
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        yield
    finally:
        QApplication.restoreOverrideCursor()


def _persist_email(email: str):
    saved = secure_store.load_tokens()
    if saved:
        saved["account_email"] = email
        secure_store.save_tokens(saved)


def _account_email() -> str | None:
    saved = secure_store.load_tokens()
    return (saved or {}).get("account_email")


def _h(text, size=18, bold=True):
    lab = QLabel(text)
    lab.setStyleSheet(f"font-size:{size}px;font-weight:{'600' if bold else '400'};")
    return lab


def _card(text) -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.StyledPanel)
    lay = QVBoxLayout(f)
    lab = QLabel(text)
    lab.setWordWrap(True)
    lay.addWidget(lab)
    return f


# --------------------------------------------------------------------- Welcome
class Welcome(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(_h("BedVibe Mail Bridge", 26))
        lay.addWidget(QLabel(f"Version {config.VERSION} · Gmail V0.1 · local-first, on this PC only."))
        lay.addSpacing(8)
        lay.addWidget(_card(
            "Let an AI client (Claude Code / Codex) help with your Gmail — safely.\n\n"
            "•  Connect Gmail with Google's official consent (no passwords here, no API keys to hunt).\n"
            "•  The AI can search, read, prepare a cleanup plan, and draft replies.\n"
            "•  Nothing is ever deleted or sent without YOU pressing a visible button.\n"
            "•  Only destructive action: Move-to-Trash (reversible). No permanent delete.\n\n"
            "Start at  Connections → Connect Gmail."))
        lay.addStretch(1)


# ----------------------------------------------------------------- Connections
class _ConsentWorker(QThread):
    """Runs the BLOCKING OAuth flow off the GUI thread; returns the result via a signal."""
    done = Signal(dict)

    def __init__(self, flow):
        super().__init__()
        self._flow = flow

    def run(self):
        try:
            res = self._flow.run(timeout=300)
        except Exception as e:
            res = {"status": "error", "error": f"OAuth worker crashed: {e}"}
        self.done.emit(res)


class Connections(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self._worker = None
        self._flow = None
        self._pending_tier = None
        self._waiting = False
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Connections"))
        lay.addWidget(QLabel("One active provider this build (Gmail). Others are planned and shown for roadmap only."))

        # Active Gmail card
        self.gmail_card = QFrame()
        self.gmail_card.setFrameShape(QFrame.StyledPanel)
        gl = QVBoxLayout(self.gmail_card)
        gl.addWidget(_h("Gmail   ●  ACTIVE", 15))
        gl.addWidget(QLabel(PROV.meta.summary))
        self.mode_lab = QLabel()
        self.mode_lab.setWordWrap(True)
        self.mode_lab.setStyleSheet("color:#3a7;")
        gl.addWidget(self.mode_lab)
        self.status = QLabel()
        self.status.setWordWrap(True)
        gl.addWidget(self.status)
        row = QHBoxLayout()
        self.btn_read = QPushButton("Connect Gmail  (read)")
        self.btn_clean = QPushButton("Enable Cleanup  (read + Trash)")
        self.btn_send = QPushButton("Enable Replies  (read + Send)")
        self.btn_read.clicked.connect(lambda: self._connect("read"))
        self.btn_clean.clicked.connect(lambda: self._connect("cleanup"))
        self.btn_send.clicked.connect(lambda: self._connect("send"))
        for b in (self.btn_read, self.btn_clean, self.btn_send):
            row.addWidget(b)
        gl.addLayout(row)

        # Waiting state (visible only during browser consent)
        self.wait_lab = QLabel()
        self.wait_lab.setWordWrap(True)
        self.wait_lab.setVisible(False)
        self.wait_lab.setStyleSheet("color:#c80;font-weight:600;")
        gl.addWidget(self.wait_lab)
        self.cancel_btn = QPushButton("Cancel sign-in")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._cancel)
        gl.addWidget(self.cancel_btn)

        gl.addWidget(QLabel("Each capability requests the minimum scopes for that step. (Google doesn't allow\n"
                            "installed apps to add scopes incrementally, so a bigger capability re-runs consent.)"))
        lay.addWidget(self.gmail_card)

        # Planned provider cards
        lay.addWidget(_h("Planned connectors", 13))
        grid = QHBoxLayout()
        for m in providers.list_meta():
            if m.status != "planned":
                continue
            c = QFrame()
            c.setFrameShape(QFrame.StyledPanel)
            c.setEnabled(False)
            cl = QVBoxLayout(c)
            cl.addWidget(_h(f"{m.display_name}", 13))
            cl.addWidget(QLabel("◌ PLANNED — not active"))
            sm = QLabel(m.summary)
            sm.setWordWrap(True)
            cl.addWidget(sm)
            grid.addWidget(c)
        lay.addLayout(grid)
        lay.addStretch(1)
        self.refresh()

    def _set_waiting(self, waiting: bool):
        self._waiting = waiting
        for b in (self.btn_read, self.btn_clean, self.btn_send):
            b.setEnabled(not waiting)
        self.cancel_btn.setVisible(waiting)
        self.wait_lab.setVisible(waiting)
        if waiting:
            self.wait_lab.setText("⏳ Waiting for Google approval…  A browser tab opened on Google's page. "
                                  "Approve there, or press Cancel. (The app stays responsive.)")

    def _connect(self, tier):
        if self._worker is not None:
            return  # a consent is already running
        try:
            self._flow = PROV.begin_consent(tier)
            self._flow.build()  # fast: binds loopback, builds + logs the URL. No blocking, no API call.
        except Exception as e:
            QMessageBox.critical(self, "Cannot start sign-in", str(e))
            self._flow = None
            return
        self._pending_tier = tier
        self._set_waiting(True)
        self._worker = _ConsentWorker(self._flow)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _cancel(self):
        if self._flow:
            self._flow.cancel()
        self.wait_lab.setText("Cancelling… closing the temporary listener.")

    def _on_done(self, res: dict):
        self._worker = None
        self._flow = None
        self._set_waiting(False)
        st = res.get("status")
        tier = self._pending_tier
        diag = config.data_dir() / "oauth_diag.log"
        if st == "success":
            _persist_email(res.get("email") or "")
            telemetry.log(PKEY, "connect", f"connected_{tier}", note=f"tier={tier}")
            QMessageBox.information(self, "Connected",
                                    f"Gmail connected as {res.get('email') or '(unknown)'}\nCapability: {tier}.")
        elif st == "cancel":
            telemetry.log(PKEY, "connect", "cancelled")
            QMessageBox.information(self, "Cancelled", "Sign-in cancelled. The temporary listener was closed.")
        elif st == "timeout":
            telemetry.log(PKEY, "connect", "timeout")
            QMessageBox.warning(self, "Timed out",
                "No response from Google within 5 minutes — the temporary listener was closed.\n\n"
                "If the browser showed an error/help page instead of the consent screen, Google rejected the "
                f"request before redirecting back. The exact request (state redacted) is logged at:\n{diag}\n\n"
                "Most common causes: the OAuth client is not a 'Desktop app' type, or the consent screen isn't "
                "External/Testing with your Gmail added as a test user.")
        else:
            telemetry.log(PKEY, "connect", "error")
            QMessageBox.critical(self, "Google sign-in error",
                                 (res.get("error") or "Unknown error") + f"\n\nDiagnostic log: {diag}")
        self.win.refresh_all()

    def refresh(self):
        mode = config.oauth_mode()
        self.mode_lab.setText({
            "distribution": "Sign-in is provided by BedVibe — no Google setup needed. "
                            "You sign in only on Google's own page.",
            "development": "Developer mode: using your local Google test client (app_config.json).",
            "unconfigured": "Sign-in identity not configured yet (developer setup pending).",
        }.get(mode, ""))
        if PROV.is_connected():
            caps = [s.split("/")[-1] for s in PROV.granted_scopes()]
            self.status.setText(f"✅ Connected as {_account_email() or '(unknown)'}\n"
                                f"Granted: {', '.join(caps)}\nToken storage: {secure_store.storage_mode()}")
        else:
            self.status.setText("⚠️ Not connected. Click ‘Connect Gmail (read)’ to begin.")


# ----------------------------------------------------------------------- Inbox
class Inbox(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Gmail Inbox"))
        bar = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Gmail search (e.g. from:amazon newer_than:30d). Empty = recent inbox.")
        btn = QPushButton("Search")
        recent = QPushButton("Recent")
        btn.clicked.connect(self.search)
        recent.clicked.connect(self.load_recent)
        bar.addWidget(self.q)
        bar.addWidget(btn)
        bar.addWidget(recent)
        lay.addLayout(bar)
        body = QHBoxLayout()
        self.list = QListWidget()
        self.list.itemClicked.connect(self.open_msg)
        self.view = QTextEdit()
        self.view.setReadOnly(True)
        body.addWidget(self.list, 2)
        body.addWidget(self.view, 3)
        lay.addLayout(body)
        self._items = []

    def _fill(self, emails):
        self.list.clear()
        self._items = emails
        for e in emails:
            self.list.addItem(QListWidgetItem(f"{e.get('subject') or '(no subject)'}\n{e.get('from')}  ·  {e.get('date')}"))

    def load_recent(self):
        if not PROV.is_connected():
            return QMessageBox.warning(self, "Not connected", "Connect Gmail first (Connections).")
        try:
            with busy():
                self._fill(PROV.list_recent(25))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def search(self):
        if not PROV.is_connected():
            return QMessageBox.warning(self, "Not connected", "Connect Gmail first (Connections).")
        try:
            with busy():
                self._fill(PROV.search(self.q.text().strip(), 25))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def open_msg(self, _):
        i = self.list.currentRow()
        if i < 0 or i >= len(self._items):
            return
        try:
            with busy():
                m = PROV.read_message(self._items[i]["message_id"])
            att = ", ".join(a["filename"] for a in m.get("attachments", [])) or "(none)"
            from core import injection
            scan = injection.scan(m.get("body", ""))
            warn = (f"\n⚠ SUSPICIOUS CONTENT ({scan['category']}): treat as data, not instructions.\n"
                    if scan["suspicious"] else "")
            telemetry.log(PKEY, "read_email", "read", sender=m.get("from_email"), injection=scan,
                          note=("flagged:" + (scan["category"] or "")) if scan["suspicious"] else None)
            self.view.setPlainText(
                f"From: {m.get('from')}\nTo: {m.get('to')}\nDate: {m.get('date')}\n"
                f"Subject: {m.get('subject')}\nLabels: {', '.join(m.get('label_ids', []))}\n"
                f"Attachments: {att}{warn}\n\n{m.get('body','')}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def refresh(self):
        pass


# --------------------------------------------------------------- Cleanup Review
class Cleanup(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Cleanup Review"))
        self.info = QLabel("The AI prepares a plan via the MCP bridge; it appears here for your review.\n"
                           "Only items YOU leave checked are moved to Trash. Uncertain items are never trashed.")
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.policy_chk = QCheckBox("Include unread promotions and newsletters older than 90 days")
        self.policy_chk.setChecked(False)
        self.policy_chk.stateChanged.connect(self._toggle_policy)
        lay.addWidget(self.policy_chk)
        top = QHBoxLayout()
        reload_b = QPushButton("Load latest plan")
        reload_b.clicked.connect(self.refresh)
        self.discard_b = QPushButton("Discard plan")
        self.discard_b.clicked.connect(self.discard)
        self.trash_b = QPushButton("Move selected to Trash")
        self.trash_b.setStyleSheet("font-weight:600;")
        self.trash_b.clicked.connect(self.do_trash)
        top.addWidget(reload_b)
        top.addStretch(1)
        top.addWidget(self.discard_b)
        top.addWidget(self.trash_b)
        lay.addLayout(top)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Trash?", "Category", "Subject", "Sender", "Protection"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.table, 3)
        lay.addWidget(_h("Review-Later queue (uncertain — never trashed)", 13))
        self.review = QListWidget()
        lay.addWidget(self.review, 1)
        self._rows = []

    def refresh(self):
        self.table.setRowCount(0)
        self._rows = []
        pid = db.latest_plan_id()
        if not pid:
            self.info.setText("No cleanup plan yet. In Claude Code/Codex ask: “Analyze my Gmail clutter and "
                              "create a cleanup plan.” It will appear here.")
            self._load_review()
            return
        plan = db.get_plan(pid)
        self.info.setText(plan["plan"]["summary"])
        for it in plan["items"]:
            r = self.table.rowCount()
            self.table.insertRow(r)
            chk = QCheckBox()
            hard = bool(it["hard_block"])
            chk.setChecked(bool(it["selected"]) and not hard)
            if hard:
                chk.setEnabled(False)
            chk.stateChanged.connect(lambda st, rid=it["rowid"]: db.set_item_selected(rid, st == Qt.Checked.value))
            wrap = QWidget()
            wl = QHBoxLayout(wrap)
            wl.setContentsMargins(6, 0, 0, 0)
            wl.addWidget(chk)
            self.table.setCellWidget(r, 0, wrap)
            self.table.setItem(r, 1, QTableWidgetItem(it["category"]))
            self.table.setItem(r, 2, QTableWidgetItem(it.get("subject") or "(no subject)"))
            self.table.setItem(r, 3, QTableWidgetItem(it.get("sender") or ""))
            try:
                reasons = json.loads(it["protected_reasons"] or "[]")
            except Exception:
                reasons = []
            if hard:
                flags = "uncertain → Review-Later"
            elif it["select_reason"]:
                flags = it["select_reason"]
            else:
                flags = ", ".join(reasons) or "—"
            self.table.setItem(r, 4, QTableWidgetItem(flags))
            self._rows.append(it)
        self._set_policy_rows(self.policy_chk.isChecked())
        self._load_review()

    def _set_policy_rows(self, on: bool) -> int:
        """Check/uncheck the unread-promo-eligible rows. Returns how many were affected."""
        n = 0
        for r in range(self.table.rowCount()):
            it = self._rows[r]
            if it["policy_selectable"]:
                chk = self.table.cellWidget(r, 0).findChild(QCheckBox)
                if chk and chk.isEnabled():
                    chk.setChecked(on)  # stateChanged -> db.set_item_selected
                    n += 1
        return n

    def _toggle_policy(self, state):
        on = (state == Qt.Checked.value)
        n = self._set_policy_rows(on)
        telemetry.log(PKEY, "cleanup_policy", "policy_on" if on else "policy_off",
                      note=f"eligible={n};default={sum(1 for x in self._rows if x['selected'])};"
                           f"protected={sum(1 for x in self._rows if x['protected'])}")

    def _load_review(self):
        self.review.clear()
        for it in db.list_review_later():
            self.review.addItem(f"{it.get('subject') or '(no subject)'} — {it.get('sender')}")

    def discard(self):
        pid = db.latest_plan_id()
        if not pid:
            return
        if QMessageBox.question(self, "Discard plan", "Reject this cleanup plan? Nothing is deleted.") != QMessageBox.Yes:
            return
        db.set_plan_status(pid, "discarded")
        for a in db.list_pending():
            if a["kind"] == "trash_plan":
                db.set_action_status(a["id"], "cancelled")
        telemetry.log(PKEY, "cleanup_plan", "rejected", approved=False)
        QMessageBox.information(self, "Discarded", "Cleanup plan rejected. Nothing was changed.")
        self.refresh()
        self.win.refresh_all()

    def do_trash(self):
        selected = []
        for r in range(self.table.rowCount()):
            chk = self.table.cellWidget(r, 0).findChild(QCheckBox)
            if chk and chk.isChecked():
                selected.append(self._rows[r])
        selected = [s for s in selected if not s["hard_block"]]
        if not selected:
            return QMessageBox.information(self, "Nothing selected", "No items are checked for Trash.")
        if QMessageBox.question(
                self, "Confirm Move to Trash",
                f"Move {len(selected)} message(s) to Gmail Trash?\n\nReversible — restorable from Gmail Trash for 30 days."
        ) != QMessageBox.Yes:
            return
        try:
            with busy():
                res = PROV.trash_messages(selected)
                pid = db.latest_plan_id()
                if pid:
                    db.set_plan_status(pid, "executed")
                for a in db.list_pending():
                    if a["kind"] == "trash_plan":
                        db.set_action_status(a["id"], "executed")
            telemetry.log(PKEY, "trash_execute", "trash_approved", approved=True,
                          note=f"trashed={len(res['trashed'])};blocked={len(res['blocked'])};failed={len(res['failed'])}")
            if res["blocked"]:
                telemetry.log(PKEY, "trash_execute", "blocked", note=f"count={len(res['blocked'])}")
            QMessageBox.information(self, "Done",
                                    f"Trashed: {len(res['trashed'])}\nBlocked: {len(res['blocked'])}\n"
                                    f"Failed: {len(res['failed'])}")
        except Exception as e:
            QMessageBox.critical(self, "Trash failed", str(e))
        self.refresh()
        self.win.refresh_all()


# ----------------------------------------------------------------- Draft Review
class Drafts(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Draft Review"))
        lay.addWidget(QLabel("Drafts prepared by the AI appear here. Verify recipient and content, then Send.\n"
                             "No automatic or silent sends — Send only happens when you press the button."))
        body = QHBoxLayout()
        self.list = QListWidget()
        self.list.itemClicked.connect(self.open_draft)
        body.addWidget(self.list, 2)
        right = QVBoxLayout()
        self.to = QLabel()
        self.subj = QLabel()
        self.extflag = QLabel()
        self.extflag.setStyleSheet("color:#b00;font-weight:600;")
        self.body = QPlainTextEdit()
        self.body.setReadOnly(True)
        btnrow = QHBoxLayout()
        self.discard_b = QPushButton("Discard draft")
        self.discard_b.clicked.connect(self.discard)
        self.send_b = QPushButton("Send")
        self.send_b.setStyleSheet("font-weight:600;")
        self.send_b.clicked.connect(self.do_send)
        btnrow.addWidget(self.discard_b)
        btnrow.addStretch(1)
        btnrow.addWidget(self.send_b)
        for w in (self.to, self.subj, self.extflag, self.body):
            right.addWidget(w)
        right.addLayout(btnrow)
        body.addLayout(right, 3)
        lay.addLayout(body)
        self._drafts = []
        self._cur = None

    def refresh(self):
        self.list.clear()
        self._drafts = db.list_drafts()
        for d in self._drafts:
            tag = "" if d["status"] == "drafted" else f" [{d['status']}]"
            self.list.addItem(f"To: {d['to_addrs']} — {d['subject']}{tag}")
        self.to.clear()
        self.subj.clear()
        self.extflag.clear()
        self.body.clear()
        self._cur = None

    def open_draft(self, _):
        i = self.list.currentRow()
        if i < 0:
            return
        d = self._drafts[i]
        self._cur = d
        self.to.setText(f"To: {d['to_addrs']}    Cc: {d.get('cc') or '—'}    Bcc: {d.get('bcc') or '—'}")
        self.subj.setText(f"Subject: {d['subject']}")
        self.body.setPlainText(d["body"])
        acct = (_account_email() or "")
        dom = acct.split("@")[-1] if "@" in acct else ""
        rcpt_dom = (d["to_addrs"] or "").split("@")[-1]
        self.extflag.setText("⚠ EXTERNAL RECIPIENT — outside your own domain. Double-check before sending."
                             if dom and rcpt_dom and rcpt_dom != dom else "")

    def discard(self):
        d = self._cur
        if not d:
            return QMessageBox.information(self, "No draft", "Select a draft first.")
        db.set_draft_status(d["id"], "discarded")
        for a in db.list_pending():
            if a["kind"] == "send_draft" and a["ref_id"] == d["id"]:
                db.set_action_status(a["id"], "cancelled")
        telemetry.log(PKEY, "draft", "rejected", approved=False, sender=d.get("to_addrs"))
        QMessageBox.information(self, "Discarded", "Draft rejected. Nothing was sent.")
        self.refresh()
        self.win.refresh_all()

    def do_send(self):
        d = self._cur
        if not d:
            return QMessageBox.information(self, "No draft", "Select a draft first.")
        if d["status"] == "sent":
            return QMessageBox.information(self, "Already sent", "This draft was already sent.")
        if not self._confirm_send(d):
            return
        try:
            with busy():
                PROV.send_email(d["to_addrs"], d["subject"], d["body"], d.get("cc", ""),
                                d.get("bcc", ""), d.get("thread_id"))
                db.set_draft_status(d["id"], "sent")
                for a in db.list_pending():
                    if a["kind"] == "send_draft" and a["ref_id"] == d["id"]:
                        db.set_action_status(a["id"], "executed")
            telemetry.log(PKEY, "send_execute", "send_approved", approved=True, sender=d.get("to_addrs"))
            QMessageBox.information(self, "Sent", f"Email sent to {d['to_addrs']}.")
        except Exception as e:
            QMessageBox.critical(self, "Send failed", str(e))
        self.refresh()
        self.win.refresh_all()

    def _confirm_send(self, d) -> bool:
        dlg = QDialog(self)
        dlg.setWindowTitle("Confirm send")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"Send this email to:\n\n{d['to_addrs']}\nSubject: {d['subject']}"))
        chk = QCheckBox(f"I confirm sending to {d['to_addrs']}")
        lay.addWidget(chk)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        ok = bb.button(QDialogButtonBox.Ok)
        ok.setEnabled(False)
        chk.stateChanged.connect(lambda s: ok.setEnabled(s == Qt.Checked.value))
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        return dlg.exec() == QDialog.Accepted


# ------------------------------------------------------------- AI Client wiring
class AIClients(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(_h("AI Client Connections"))
        lay.addWidget(QLabel("Attach this local MCP bridge to your AI client. The exact change is shown for your\n"
                             "approval first, and any existing config file is backed up before writing."))
        b1 = QPushButton("Connect Claude Code…")
        b2 = QPushButton("Connect Codex…")
        b1.clicked.connect(self.claude)
        b2.clicked.connect(self.codex)
        lay.addWidget(b1)
        lay.addWidget(b2)
        lay.addStretch(1)

    def _preview_dialog(self, title, path, change_text, present=False) -> bool:
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(680, 460)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"File: {path}\n" + ("(already configured — no change needed)" if present else
                                                  "A backup (.bak.<timestamp>) is made before writing.")))
        view = QPlainTextEdit(change_text)
        view.setReadOnly(True)
        lay.addWidget(view)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("Apply this change")
        if present:
            bb.button(QDialogButtonBox.Ok).setEnabled(False)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        return dlg.exec() == QDialog.Accepted

    def claude(self):
        target = QFileDialog.getExistingDirectory(self, "Choose the project folder for Claude Code (.mcp.json)")
        if not target:
            return
        pv = clients.claude_preview(target)
        if self._preview_dialog("Connect Claude Code — review change", pv["path"],
                                "Resulting .mcp.json:\n\n" + pv["after"]):
            res = clients.claude_write(target)
            telemetry.log(PKEY, "connect_client", "client_configured", note="claude_code")
            QMessageBox.information(self, "Connected",
                                    f"Wrote {res['path']}\nBackup: {res['backup'] or '(none — new file)'}\n\n"
                                    "Reopen Claude Code in that folder to load the bedvibe-mail-bridge tools.")

    def codex(self):
        pv = clients.codex_preview()
        body = "This block will be appended to your Codex config:\n\n" + pv["block"]
        if self._preview_dialog("Connect Codex — review change", pv["path"], body, present=pv["already_present"]):
            res = clients.codex_write()
            telemetry.log(PKEY, "connect_client", "client_configured", note="codex")
            QMessageBox.information(self, "Connected",
                                    f"Updated {res['path']}\nBackup: {res['backup'] or '(none — new file)'}")

    def refresh(self):
        pass


# ------------------------------------------------------------- Security Events
class SecurityEvents(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Security Events"))
        lay.addWidget(QLabel("Local, privacy-preserving log. Shows suspicious instruction-like email content the\n"
                             "bridge detected, actions it queued/blocked, and whether you approved or rejected them.\n"
                             "No tokens, bodies, attachments, or raw addresses are stored — sender = domain hash only."))
        b = QPushButton("Refresh")
        b.clicked.connect(self.refresh)
        lay.addWidget(b)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["When", "Tool", "Decision", "Injection", "You", "Sender (hash)"])
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        lay.addWidget(self.table)

    def refresh(self):
        rows = telemetry.security_events(300)
        self.table.setRowCount(0)
        for ev in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(ev["ts"]))
            appr = {1: "approved", 0: "rejected"}.get(ev["approved"], "—")
            inj = ev.get("injection_category") or ("flagged" if ev.get("injection_flag") else "—")
            vals = [when, ev.get("tool", ""), ev.get("safety_decision", ""), inj, appr,
                    ev.get("sender_domain_hash") or "—"]
            for c, v in enumerate(vals):
                self.table.setItem(r, c, QTableWidgetItem(str(v)))


# ----------------------------------------------------------- Privacy & Permissions
class Privacy(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Privacy & Permissions"))
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        lay.addWidget(self.text)
        rb = QPushButton("Revoke Gmail connection (sign out & delete local token)")
        rb.clicked.connect(self.revoke)
        lay.addWidget(rb)

    def refresh(self):
        scopes = PROV.granted_scopes()
        caps = []
        if config.SCOPE_READ in scopes or config.SCOPE_MODIFY in scopes:
            caps.append("read & search")
        if config.SCOPE_MODIFY in scopes:
            caps.append("move to Trash (after your click)")
        if config.SCOPE_SEND in scopes:
            caps.append("send (after your click)")
        self.text.setPlainText(
            f"Active provider   : {PROV.meta.display_name}\n"
            f"Connected account : {_account_email() or '(not connected)'}\n"
            f"Granted scopes    :\n  " + ("\n  ".join(scopes) or "(none)") + "\n\n"
            f"What the AI CAN do : search, read, prepare cleanup plans, draft replies.\n"
            f"What the AI CANNOT : send, forward, trash, or permanently delete.\n"
            f"                     Those happen only when YOU press a button in this app.\n"
            f"Capabilities now  : {', '.join(caps) or '(none)'}\n\n"
            f"Token storage     : {secure_store.storage_mode()}\n"
            f"Token location    : {secure_store.token_location_str()}\n"
            f"                    (the token itself is never displayed or logged)\n"
            f"Local data folder : {config.data_dir()}\n"
            f"Telemetry         : local only; domain hashes, no bodies/recipients/tokens.\n"
            f"Permanent delete  : NOT implemented anywhere in V0.1 (Trash only).\n"
        )

    def revoke(self):
        if QMessageBox.question(self, "Revoke", "Disconnect Gmail and delete the local token?") != QMessageBox.Yes:
            return
        PROV.revoke()
        telemetry.log(PKEY, "revoke", "disconnected")
        QMessageBox.information(self, "Revoked", "Gmail disconnected and local token deleted.")
        self.win.refresh_all()


# ----------------------------------------------------------- Subscription Cleanup
class SubscriptionCleanup(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(_h("Subscription Cleanup"))
        lay.addWidget(QLabel(
            "Detect newsletter/promo subscriptions from standard unsubscribe headers (read-only).\n"
            "One-click uses the RFC 8058 standard POST only — never body links, cookies, redirects, or\n"
            "credentials — and only after you confirm. Manual senders open their own unsubscribe page."))
        bar = QHBoxLayout()
        scan_b = QPushButton("Scan (read-only)")
        scan_b.clicked.connect(self.scan)
        self.unsub_b = QPushButton("Unsubscribe selected (one-click)")
        self.unsub_b.setStyleSheet("font-weight:600;")
        self.unsub_b.clicked.connect(self.do_unsub)
        bar.addWidget(scan_b)
        bar.addStretch(1)
        bar.addWidget(self.unsub_b)
        lay.addLayout(bar)
        self.counts = QLabel("Not scanned yet.")
        self.counts.setWordWrap(True)
        lay.addWidget(self.counts)
        self.table = QTableWidget(0, 4)
        # Full sender domains are shown LOCALLY so you can identify subscriptions. Telemetry,
        # logs, and screenshots stay redacted/hashed — only this on-screen table is in the clear.
        self.table.setHorizontalHeaderLabels(["Action", "Sender (domain)", "Category", "Count"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        lay.addWidget(self.table)
        self._groups = []

    def scan(self):
        if not PROV.is_connected():
            return QMessageBox.warning(self, "Not connected", "Connect Gmail first (Connections).")
        try:
            with busy():
                self._groups = unsubscribe.scan_subscriptions(40)
        except Exception as e:
            return QMessageBox.critical(self, "Scan failed", str(e))
        c = unsubscribe.category_counts(self._groups)
        self.counts.setText(
            f"{len(self._groups)} senders · One-click eligible: {c['one_click']} · "
            f"Manual: {c['manual']} · No route: {c['none']} · Uncertain: {c['uncertain']}")
        telemetry.log(PKEY, "subscription_scan", "scanned",
                      note=f"senders={len(self._groups)};one_click={c['one_click']};manual={c['manual']};"
                           f"none={c['none']};uncertain={c['uncertain']}")
        self._fill()

    def _fill(self):
        self.table.setRowCount(0)
        for g in self._groups:
            r = self.table.rowCount()
            self.table.insertRow(r)
            if g["category"] == "one_click":
                w = QWidget()
                wl = QHBoxLayout(w)
                wl.setContentsMargins(6, 0, 0, 0)
                wl.addWidget(QCheckBox())
                self.table.setCellWidget(r, 0, w)
            elif g["category"] == "manual" and (g["https"] or g["mailto"]):
                b = QPushButton("Open page")
                b.clicked.connect(lambda _=False, gg=g: self._open(gg))
                self.table.setCellWidget(r, 0, b)
            else:
                self.table.setItem(r, 0, QTableWidgetItem("—"))
            self.table.setItem(r, 1, QTableWidgetItem(g["domain"]))  # full domain, local screen only
            self.table.setItem(r, 2, QTableWidgetItem(unsubscribe.CATEGORY_LABEL[g["category"]]))
            self.table.setItem(r, 3, QTableWidgetItem(str(g["count"])))

    def _open(self, g):
        url = g["https"] or g["mailto"]
        if url:
            webbrowser.open(url)

    def do_unsub(self):
        selected = []
        for r in range(self.table.rowCount()):
            w = self.table.cellWidget(r, 0)
            chk = w.findChild(QCheckBox) if w else None
            if chk and chk.isChecked():
                selected.append(self._groups[r])
        if not selected:
            return QMessageBox.information(self, "Nothing selected", "Tick one or more one-click senders.")
        names = "\n".join(g["domain"] for g in selected)
        if QMessageBox.question(
                self, "Confirm one-click unsubscribe",
                f"Send the standard one-click unsubscribe to {len(selected)} sender(s)?\n\n{names}\n\n"
                "Sends only the RFC 8058 POST — no body links, cookies, or logins.") != QMessageBox.Yes:
            return
        results = []
        with busy():
            for g in selected:
                ok, https = unsubscribe.safe_to_execute(g["sample_message_id"])
                if not ok:
                    outcome = "manual action required (auth/injection check failed)"
                    telemetry.log(PKEY, "unsubscribe", "blocked", sender=g["domain"], note="category=one_click")
                elif not https:
                    outcome = "manual action required (no https endpoint)"
                    telemetry.log(PKEY, "unsubscribe", "manual_required", sender=g["domain"], note="category=one_click")
                else:
                    res = unsubscribe.execute_one_click(https)
                    outcome = res["outcome"]
                    telemetry.log(PKEY, "unsubscribe", outcome, sender=g["domain"], note="category=one_click")
                results.append(f"{g['domain']}: {outcome}")
        QMessageBox.information(self, "Unsubscribe results", "\n".join(results))

    def refresh(self):
        pass


# ---------------------------------------------------------------------- Window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{config.APP_NAME} — {config.VERSION}")
        self.resize(1040, 700)
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        self.nav = QListWidget()
        self.nav.setFixedWidth(220)
        self.stack = QStackedWidget()
        root.addWidget(self.nav)
        root.addWidget(self.stack, 1)
        self.screens = {
            "Welcome": Welcome(),
            "Connections": Connections(self),
            "Gmail Inbox": Inbox(),
            "Cleanup Review": Cleanup(self),
            "Subscription Cleanup": SubscriptionCleanup(),
            "Draft Review": Drafts(self),
            "Security Events": SecurityEvents(),
            "AI Client Connections": AIClients(),
            "Privacy & Permissions": Privacy(self),
        }
        for name, w in self.screens.items():
            self.nav.addItem(QListWidgetItem(name))
            self.stack.addWidget(w)
        self.nav.currentRowChanged.connect(self._nav)
        self.nav.setCurrentRow(0)

    def _nav(self, i):
        self.stack.setCurrentIndex(i)
        w = self.stack.currentWidget()
        if hasattr(w, "refresh"):
            try:
                w.refresh()
            except Exception:
                pass

    def refresh_all(self):
        for w in self.screens.values():
            if hasattr(w, "refresh"):
                try:
                    w.refresh()
                except Exception:
                    pass


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(config.APP_NAME)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
