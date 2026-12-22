/* Routine Manager Lovelace Card – native Home Assistant style */
class RoutineManagerCard extends HTMLElement {
  static getStubConfig() {
    return { title: "Routinen", show_inactive: false, show_end_time: false };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "show_inactive", selector: { boolean: {} } },
        { name: "show_end_time", selector: { boolean: {} } }
      ]
    };
  }

  getGridOptions() {
    return { columns: 12, rows: 4, min_rows: 3 };
  }

  setConfig(config) {
    this.config = { title: "Routinen", show_inactive: false, show_end_time: false, ...config };
    this._loaded = false;
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._loaded) {
      this._loaded = true;
      this.loadRoutines();
    }
  }

  getCardSize() { return 5; }

  async callAction(service, data = {}) {
    const result = await this._hass.callWS({
      type: "call_service", domain: "routine_manager", service,
      service_data: data, return_response: true
    });
    return result && result.response ? result.response : result;
  }

  async loadRoutines() {
    if (!this._hass) return;
    this.setBusy(true);
    try {
      const result = await this.callAction("get_routines");
      this.routines = result?.routines || [];
      this.render();
    } catch (error) { this.showError(error); }
    finally { this.setBusy(false); }
  }

  setBusy(busy) {
    this.busy = busy;
    this.querySelectorAll?.("button, ha-button, ha-icon-button").forEach(button => button.disabled = busy);
  }

  esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    })[char]);
  }

  showError(error) {
    const target = this.querySelector("#rm-message");
    if (target) {
      target.textContent = "Fehler: " + (error?.message || String(error));
      target.className = "message error";
    } else console.error("Routine Manager:", error);
  }

  notify(message) {
    const target = this.querySelector("#rm-message");
    if (target) {
      target.textContent = message;
      target.className = "message";
    }
  }

  formatDue(routine) {
    if (!routine.next_due) return { date: "–", relative: "", days: 0 };
    const [year, month, day] = routine.next_due.split("-").map(Number);
    const dueUtc = Date.UTC(year, month - 1, day);
    const now = new Date();
    const todayUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    const fallbackDays = Math.round((dueUtc - todayUtc) / 86400000);
    // Prefer Home Assistant's date difference so the label follows HA's
    // configured time zone, even when the browser is in another time zone.
    const days = Number.isFinite(Number(routine.days_until_due))
      ? Number(routine.days_until_due) : fallbackDays;
    const dateLabel = new Date(year, month - 1, day, 12).toLocaleDateString("de-DE");
    let relative;
    if (days < 0) relative = "vor " + Math.abs(days) + (days === -1 ? " Tag" : " Tagen");
    else if (days === 0) relative = "heute";
    else relative = "in " + days + (days === 1 ? " Tag" : " Tagen");
    return { date: dateLabel, relative, days };
  }

  formatTime(routine) {
    const start = routine.time || "09:00";
    if (!routine.show_end_time) return start;
    const [hours, minutes] = start.split(":").map(Number);
    const duration = Number(routine.duration_minutes || 30);
    const endMinutes = (hours * 60 + minutes + duration) % 1440;
    const end = String(Math.floor(endMinutes / 60)).padStart(2, "0") + ":" +
      String(endMinutes % 60).padStart(2, "0");
    return start + "–" + end;
  }

  renderRoutine(routine) {
    const labels = {
      overdue: "Überfällig", due_today: "Heute fällig",
      upcoming: "Demnächst", inactive: "Deaktiviert"
    };
    const icons = {
      overdue: "mdi:alert-circle",
      due_today: "mdi:calendar-today",
      upcoming: "mdi:calendar-clock",
      inactive: "mdi:pause-circle-outline"
    };
    const due = this.formatDue(routine);
    const interval = Number(routine.interval_days) === 1
      ? "Täglich" : "Alle " + routine.interval_days + " Tage";
    const status = labels[routine.status] || routine.status || "";
    const relative = routine.status === "overdue"
      ? "vor " + Math.abs(due.days) + (due.days === -1 ? " Tag" : " Tagen")
      : routine.status === "due_today" ? "heute"
      : due.relative;
    const dueText = routine.status === "overdue"
      ? status + " · " + relative + " · " + due.date
      : routine.status === "due_today"
        ? status + " · " + due.date
        : routine.status === "inactive"
          ? status + " · " + due.date
          : relative + " · " + due.date;
    const early = routine.active && routine.status === "upcoming";
    const canComplete = routine.active;
    return '<div class="routine-row">' +
      '<state-badge class="routine-badge" data-icon="' +
      this.esc(routine.icon || icons[routine.status] || "mdi:calendar-check") + '"></state-badge>' +
      '<div class="routine-info"><div class="routine-name">' + this.esc(routine.name) + '</div>' +
      '<div class="secondary">' + this.esc(routine.category || "Sonstiges") + ' · ' + interval + '</div>' +
      '<div class="tertiary ' + this.esc(routine.status) + '">' + this.esc(dueText) +
      ' · ' + this.esc(this.formatTime(routine)) + '</div></div>' +
      '<div class="row-actions">' +
      (canComplete ? '<ha-icon-button class="row-button complete" data-complete="' +
        this.esc(routine.id) + '" data-force="' + (early ? "true" : "false") +
        '" label="' + (early ? "Vorzeitig erledigen" : "Als erledigt markieren") +
        '"><ha-icon icon="mdi:check-circle-outline"></ha-icon></ha-icon-button>' : '') +
      '<ha-icon-button class="row-button" data-edit="' + this.esc(routine.id) +
      '" label="Bearbeiten"><ha-icon icon="mdi:pencil"></ha-icon></ha-icon-button>' +
      '<ha-icon-button class="row-button" data-delete="' + this.esc(routine.id) +
      '" label="Löschen"><ha-icon icon="mdi:delete-outline"></ha-icon></ha-icon-button>' +
      '</div></div>';
  }

  render() {
    if (!this.config) return;
    const routines = (this.routines || []).filter(item =>
      this.config.show_inactive || item.active
    );
    const dueCount = routines.filter(item =>
      ["overdue", "due_today"].includes(item.status)
    ).length;
    const overdueCount = routines.filter(item => item.status === "overdue").length;

    this.innerHTML = '<ha-card>' +
      '<div class="card-content">' +
      '<div class="card-toolbar"><div class="summary"><span>' + dueCount + ' fällig</span>' +
      (overdueCount ? '<span class="summary-overdue">' + overdueCount + ' überfällig</span>' : '') +
      '<span>' + routines.length + ' insgesamt</span></div>' +
      '<div class="header-tools"><ha-icon-button id="refresh" label="Aktualisieren"><ha-icon icon="mdi:refresh"></ha-icon></ha-icon-button>' +
      '<ha-icon-button id="sync" label="Nextcloud synchronisieren"><ha-icon icon="mdi:cloud-sync-outline"></ha-icon></ha-icon-button></div></div>' +
      '<div id="rm-message" role="status"></div><div class="routine-list">' +
      (routines.length ? routines.map(item => this.renderRoutine(item)).join("") :
        '<div class="empty"><ha-icon icon="mdi:check-circle-outline"></ha-icon><span>Keine Routinen vorhanden</span></div>') +
      '</div></div>' +
      '<div class="card-actions"><ha-button class="add-row" id="add" appearance="plain" variant="neutral"><ha-icon icon="mdi:plus" slot="start"></ha-icon>Routine hinzufügen</ha-button></div>' +
      '</ha-card>' +
      '<style>' +
      ':host{display:block;min-width:0;max-width:100%;color:var(--primary-text-color);container-type:inline-size}' +
      'ha-card{height:100%;width:100%;min-width:0;max-width:100%;box-sizing:border-box;overflow:hidden;display:flex;flex-direction:column;justify-content:space-between}' +
      '.card-content{box-sizing:border-box;width:100%;min-width:0;max-width:100%;padding:var(--ha-space-4);overflow:hidden}' +
      '.card-toolbar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px;min-width:0;min-height:40px;margin-bottom:var(--ha-space-2)}' +
      '.summary{display:flex;align-items:center;flex:1 1 180px;min-width:0;flex-wrap:wrap;gap:var(--ha-space-3);color:var(--secondary-text-color);font-size:var(--ha-font-size-s);line-height:var(--ha-line-height-normal);overflow-wrap:anywhere}' +
      '.summary-overdue{color:var(--error-color)}' +
      '.header-tools{display:flex;align-items:center;flex:0 0 auto;gap:0;margin-inline-end:-8px}' +
      '.routine-list{flex:1;min-height:0;display:flex;flex-direction:column;gap:var(--entities-card-row-gap,var(--card-row-gap,8px))}' +
      '.routine-row{display:grid;grid-template-columns:40px minmax(0,1fr) auto;align-items:center;width:100%;min-width:0;max-width:100%;min-height:56px;box-sizing:border-box;padding:0;gap:0;overflow:hidden}' +
      '.routine-badge{flex:0 0 40px;width:40px;height:40px}' +
      '.routine-info{padding-inline-start:16px;padding-inline-end:8px;min-width:0;width:100%;max-width:100%;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;overflow:hidden}' +
      '.routine-name{font-size:var(--ha-font-size-m);font-weight:var(--ha-font-weight-medium);line-height:var(--ha-line-height-normal);color:var(--primary-text-color);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
      '.secondary,.tertiary{font-size:var(--ha-font-size-s);line-height:var(--ha-line-height-normal);color:var(--secondary-text-color);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}' +
      '.tertiary.overdue{color:var(--error-color)}.tertiary.due_today{color:var(--warning-color,var(--primary-color))}' +
      '.row-actions{display:flex;align-items:center;justify-content:flex-end;min-width:0;gap:0;flex:0 0 auto}' +
      '.row-button{--ha-icon-button-size:40px;color:var(--secondary-text-color)}.row-button.complete{color:var(--success-color,var(--primary-color))}' +
      '.empty{display:flex;align-items:center;justify-content:center;gap:12px;padding:var(--ha-space-5) 8px;color:var(--secondary-text-color)}' +
      '.empty ha-icon{--mdc-icon-size:24px}' +
      '.card-actions{display:flex;align-items:center;min-width:0;max-width:100%;min-height:48px;overflow:hidden}' +
      '.add-row{--ha-button-justify-content:flex-start;max-width:100%;min-width:0;font-weight:var(--ha-font-weight-medium)}' +
      '#rm-message:empty{display:none}.message{padding:8px 0;color:var(--success-color);font-size:var(--ha-font-size-s)}.message.error{color:var(--error-color)}' +
      '@container (max-width:420px){.card-content{padding:12px}.summary{gap:8px;flex-basis:150px}.routine-row{grid-template-columns:36px minmax(0,1fr) auto}.routine-badge{width:36px;height:36px;flex-basis:36px}.routine-info{padding-inline-start:8px;padding-inline-end:2px}.row-button{--ha-icon-button-size:32px}.row-actions{gap:0}.routine-name{font-size:var(--ha-font-size-m)}.secondary,.tertiary{font-size:var(--ha-font-size-xs)}}@container (max-width:340px){.card-content{padding:8px}.routine-row{grid-template-columns:32px minmax(0,1fr) auto}.routine-badge{width:32px;height:32px;flex-basis:32px}.routine-info{padding-inline-start:6px;padding-inline-end:0}.row-button{--ha-icon-button-size:28px}.summary{font-size:var(--ha-font-size-xs)}}' +
      '</style></ha-card>'; 
    const nativeCard = this.querySelector("ha-card");
    nativeCard.header = this.config.title;
    this.querySelectorAll("state-badge[data-icon]").forEach(badge => {
      badge.overrideIcon = badge.dataset.icon;
    });

    this.querySelector("#refresh").addEventListener("click", () => this.loadRoutines());
    this.querySelector("#sync").addEventListener("click", () => this.syncCalendar());
    this.querySelector("#add").addEventListener("click", () => this.openEditor());
    this.querySelectorAll("[data-complete]").forEach(button =>
      button.addEventListener("click", () => this.complete(button.dataset.complete, button.dataset.force === "true"))
    );
    this.querySelectorAll("[data-edit]").forEach(button =>
      button.addEventListener("click", () => this.openEditor(button.dataset.edit))
    );
    this.querySelectorAll("[data-delete]").forEach(button =>
      button.addEventListener("click", () => this.deleteRoutine(button.dataset.delete))
    );
  }

  openEditor(id) {
    const routine = id ? this.routines.find(item => item.id === id) : null;
    const today = new Date().toLocaleDateString("en-CA");
    const statusIcons = {
      overdue: "mdi:alert-circle", due_today: "mdi:calendar-today",
      upcoming: "mdi:calendar-clock", inactive: "mdi:pause-circle-outline"
    };
    const labels = {
      name: "Name", category: "Kategorie", interval_days: "Wiederholung (Tage)",
      start_date: "Nächste Fälligkeit", time: "Uhrzeit", duration_minutes: "Dauer (Minuten)",
      icon: "Symbol für diese Routine", show_end_time: "Endzeit in der Karte anzeigen",
      reminder_enabled: "Kalendererinnerung aktivieren", reminder_minutes: "Erinnerung vorher (Minuten)"
    };
    const schema = [
      { name: "name", selector: { text: {} }, required: true },
      { name: "category", selector: { text: {} } },
      { name: "interval_days", selector: { number: { min: 1, step: 1, mode: "box" } }, required: true },
      { name: "start_date", selector: { date: {} }, required: true },
      { name: "time", selector: { time: { no_second: true } } },
      { name: "duration_minutes", selector: { number: { min: 1, max: 1440, step: 1, mode: "box" } } },
      { name: "icon", selector: { icon: {} } },
      { name: "show_end_time", selector: { boolean: {} } },
      { name: "reminder_enabled", selector: { boolean: {} } },
      { name: "reminder_minutes", selector: { number: { min: 0, max: 10080, step: 1, mode: "box" } } }
    ];
    let formData = {
      name: routine?.name || "", category: routine?.category || "Sonstiges",
      interval_days: routine?.interval_days || 7, start_date: routine?.next_due || today,
      time: routine?.time || "09:00", duration_minutes: routine?.duration_minutes || 30,
      icon: routine?.icon || statusIcons[routine?.status] || "mdi:calendar-clock",
      show_end_time: routine?.show_end_time === true,
      reminder_enabled: !routine || routine.reminder_enabled !== false,
      reminder_minutes: routine?.reminder_minutes ?? 30
    };
    const dialog = document.createElement("ha-dialog");
    dialog.headerTitle = routine ? "Routine bearbeiten" : "Neue Routine";
    dialog.width = "medium";
    dialog.open = true;
    dialog.innerHTML =
      '<ha-form id="routine-form"></ha-form>' +
      '<ha-dialog-footer slot="footer">' +
      '<ha-button slot="secondaryAction" appearance="plain" id="cancel">Abbrechen</ha-button>' +
      '<ha-button slot="primaryAction" appearance="accent" id="save">Speichern</ha-button>' +
      '</ha-dialog-footer>';
    this.appendChild(dialog);
    const form = dialog.querySelector("#routine-form");
    form.hass = this._hass;
    form.schema = schema;
    form.data = formData;
    form.computeLabel = item => labels[item.name] || item.name;
    // ha-form's own shadow-root stylesheet sets 24px between fields.
    // Apply the compact spacing directly to the rendered field elements so
    // the override wins regardless of Lit stylesheet ordering.
    const compactFormSpacing = () => {
      const root = form.shadowRoot?.querySelector(".root");
      if (!root) return;
      [...root.children].forEach((field, index, fields) => {
        if (field.hasAttribute("own-margin")) return;
        field.style.setProperty("margin-bottom", index === fields.length - 1 ? "0px" : "2px", "important");
      });
    };
    const applyCompactSpacing = () => {
      compactFormSpacing();
      const root = form.shadowRoot?.querySelector(".root");
      if (root && !form._routineSpacingObserver) {
        form._routineSpacingObserver = new MutationObserver(compactFormSpacing);
        form._routineSpacingObserver.observe(root, { childList: true });
      }
    };
    if (form.updateComplete) form.updateComplete.then(applyCompactSpacing);
    else requestAnimationFrame(applyCompactSpacing);
    form.addEventListener("value-changed", event => { formData = event.detail.value; });
    const close = () => { dialog.open = false; };
    dialog.querySelector("#cancel").addEventListener("click", close);
    dialog.addEventListener("closed", () => dialog.remove(), { once: true });
    dialog.querySelector("#save").addEventListener("click", async () => {
      if (!form.reportValidity()) return;
      const data = {
        name: String(formData.name || "").trim(),
        category: String(formData.category || "Sonstiges").trim() || "Sonstiges",
        interval_days: Number(formData.interval_days),
        start_date: formData.start_date, time: formData.time || "09:00",
        duration_minutes: Number(formData.duration_minutes || 30),
        icon: String(formData.icon || "mdi:calendar-clock"),
        show_end_time: formData.show_end_time === true,
        reminder_enabled: formData.reminder_enabled === true,
        reminder_minutes: Number(formData.reminder_minutes ?? 30)
      };
      if (!data.name || !data.start_date || !Number.isFinite(data.interval_days) || data.interval_days < 1) {
        this.showError(new Error("Bitte prüfe Name, Wiederholung und Fälligkeit."));
        return;
      }
      try {
        this.setBusy(true);
        if (routine) {
          await this.callAction("update_routine", { routine_id: routine.id, ...data });
          this.notify("Routine wurde aktualisiert.");
        } else {
          await this.callAction("create_routine", data);
          this.notify("Routine wurde erstellt.");
        }
        close();
        await this.loadRoutines();
      } catch (error) {
        this.showError(error);
      } finally {
        this.setBusy(false);
      }
    });
  }

  async complete(id, force = false) {
    const routine = this.routines.find(item => item.id === id);
    if (force) {
      const label = routine ? routine.name : "diese Routine";
      if (!window.confirm("„" + label + "“ ist noch nicht fällig. Trotzdem jetzt erledigen? Die nächste Fälligkeit beginnt dann neu ab heute.")) return;
    }
    try {
      this.setBusy(true);
      await this.callAction("complete_routine", { routine_id: id, force });
      this.notify(force ? "Vorzeitig erledigt. Das Intervall beginnt ab heute neu." : "Als erledigt markiert. Das Intervall beginnt ab heute neu.");
      await this.loadRoutines();
    } catch (error) { this.showError(error); }
    finally { this.setBusy(false); }
  }

  async deleteRoutine(id) {
    const routine = this.routines.find(item => item.id === id);
    if (!window.confirm("Routine „" + (routine?.name || "diese Routine") + "“ wirklich löschen?")) return;
    try {
      this.setBusy(true);
      await this.callAction("delete_routine", { routine_id: id });
      this.notify("Routine wurde gelöscht.");
      await this.loadRoutines();
    } catch (error) { this.showError(error); }
    finally { this.setBusy(false); }
  }

  async syncCalendar() {
    try {
      this.setBusy(true);
      const result = await this.callAction("sync_calendar", { days: 90 });
      this.notify("Nextcloud synchronisiert: " + (result?.created || 0) + " neu, " +
        (result?.updated || 0) + " aktualisiert, " + (result?.deleted || 0) + " entfernt.");
    } catch (error) { this.showError(error); }
    finally { this.setBusy(false); }
  }
}

if (!customElements.get("routine-manager-card")) {
  customElements.define("routine-manager-card", RoutineManagerCard);
}
window.customCards = window.customCards || [];
if (!window.customCards.some(card => card.type === "routine-manager-card")) {
  window.customCards.push({
    type: "routine-manager-card",
    name: "Routine Manager",
    description: "Verwalte wiederkehrende Routinen im Home-Assistant-Stil.",
    preview: true,
    documentationURL: "https://github.com/FerdiFuchs64/home-assistant-routine-manager"
  });
}
