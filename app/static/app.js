const STATUS_LABELS = {
  todo: "К выполнению",
  in_progress: "В работе",
  done: "Готово",
};

const PRIORITY_LABELS = {
  low: "Низкий",
  medium: "Средний",
  high: "Высокий",
};

const state = {
  projects: [],
  tasks: [],
  selectedProjectId: null, // null = all projects
  statusFilter: "",
  priorityFilter: "",
  searchQuery: "",
  httpLogs: [],
};

const el = {
  healthBadge: document.getElementById("health-badge"),
  healthText: document.getElementById("health-text"),
  projectsList: document.getElementById("projects-list"),
  allProjectsBtn: document.getElementById("all-projects-btn"),
  totalTasksBadge: document.getElementById("total-tasks-badge"),
  activeTitle: document.getElementById("active-title"),
  activeCountPill: document.getElementById("active-count-pill"),
  activeDescription: document.getElementById("active-description"),
  editProjectBtn: document.getElementById("edit-project-btn"),
  deleteProjectBtn: document.getElementById("delete-project-btn"),
  newProjectBtn: document.getElementById("new-project-btn"),
  newTaskBtn: document.getElementById("new-task-btn"),
  statTotal: document.getElementById("stat-total"),
  statTodo: document.getElementById("stat-todo"),
  statProgress: document.getElementById("stat-progress"),
  statDone: document.getElementById("stat-done"),
  priorityFilter: document.getElementById("priority-filter"),
  searchInput: document.getElementById("search-input"),
  tasksContainer: document.getElementById("tasks-container"),
  projectModal: document.getElementById("project-modal"),
  projectModalTitle: document.getElementById("project-modal-title"),
  projectForm: document.getElementById("project-form"),
  projectIdField: document.getElementById("project-id-field"),
  projectNameField: document.getElementById("project-name-field"),
  projectDescField: document.getElementById("project-desc-field"),
  projectFormError: document.getElementById("project-form-error"),
  taskModal: document.getElementById("task-modal"),
  taskModalTitle: document.getElementById("task-modal-title"),
  taskForm: document.getElementById("task-form"),
  taskIdField: document.getElementById("task-id-field"),
  taskProjectField: document.getElementById("task-project-field"),
  taskTitleField: document.getElementById("task-title-field"),
  taskStatusField: document.getElementById("task-status-field"),
  taskPriorityField: document.getElementById("task-priority-field"),
  taskDescField: document.getElementById("task-desc-field"),
  taskFormError: document.getElementById("task-form-error"),
  toastContainer: document.getElementById("toast-container"),
  toggleLogBtn: document.getElementById("toggle-log-btn"),
  httpLogPanel: document.getElementById("http-log-panel"),
  httpLogEntries: document.getElementById("http-log-entries"),
  logCount: document.getElementById("log-count"),
  clearLogBtn: document.getElementById("clear-log-btn"),
  closeLogBtn: document.getElementById("close-log-btn"),
};

function recordHttpLog(method, path, status, note = "") {
  const entry = {
    time: new Date().toLocaleTimeString("ru-RU"),
    method,
    path,
    status,
    note,
  };
  state.httpLogs.unshift(entry);
  if (state.httpLogs.length > 40) {
    state.httpLogs.pop();
  }
  renderHttpLogs();
}

function renderHttpLogs() {
  el.logCount.textContent = String(state.httpLogs.length);
  el.httpLogEntries.replaceChildren();

  if (state.httpLogs.length === 0) {
    const empty = document.createElement("div");
    empty.className = "log-time";
    empty.textContent = "Запросов пока нет.";
    el.httpLogEntries.appendChild(empty);
    return;
  }

  for (const item of state.httpLogs) {
    const row = document.createElement("div");
    row.className = "log-row";

    const time = document.createElement("span");
    time.className = "log-time";
    time.textContent = item.time;

    const method = document.createElement("span");
    method.className = "log-method";
    method.textContent = item.method;

    const path = document.createElement("span");
    path.textContent = item.path;

    const status = document.createElement("span");
    status.className = item.status >= 200 && item.status < 300 ? "log-status-ok" : "log-status-err";
    status.textContent = `-> ${item.status}`;

    row.append(time, method, path, status);
    if (item.note) {
      const note = document.createElement("span");
      note.className = "log-time";
      note.textContent = `(${item.note})`;
      row.appendChild(note);
    }
    el.httpLogEntries.appendChild(row);
  }
}

function showToast(message, type = "success") {
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  el.toastContainer.appendChild(toast);
  setTimeout(() => {
    toast.remove();
  }, 3500);
}

function formatApiError(data, status) {
  if (!data) {
    return `HTTP ${status}: ошибка сервера`;
  }
  if (Array.isArray(data.details) && data.details.length > 0) {
    return data.details.map((d) => `${d.field}: ${d.message}`).join("; ");
  }
  return data.message || `HTTP ${status}`;
}

async function apiRequest(path, options = {}) {
  const method = options.method || "GET";
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(path, { ...options, headers });
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const errMsg = formatApiError(data, response.status);
    recordHttpLog(method, path, response.status, errMsg);
    const err = new Error(errMsg);
    err.status = response.status;
    err.data = data;
    throw err;
  }

  recordHttpLog(method, path, response.status);
  return data;
}

async function checkHealth() {
  try {
    const data = await apiRequest("/health");
    if (data.status === "ok") {
      el.healthBadge.className = "health-badge health-ok";
      el.healthText.textContent = "API и PostgreSQL активны";
      return;
    }
  } catch {
    // handled below
  }
  el.healthBadge.className = "health-badge health-err";
  el.healthText.textContent = "Нет связи с БД";
}

async function loadData() {
  const [projects, tasks] = await Promise.all([
    apiRequest("/projects?limit=100"),
    apiRequest("/tasks?limit=100"),
  ]);
  state.projects = projects;
  state.tasks = tasks;

  if (
    state.selectedProjectId !== null &&
    !state.projects.some((p) => p.id === state.selectedProjectId)
  ) {
    state.selectedProjectId = null;
  }

  renderAll();
}

function getVisibleTasks() {
  const query = state.searchQuery.trim().toLowerCase();
  return state.tasks.filter((task) => {
    if (state.selectedProjectId !== null && task.project_id !== state.selectedProjectId) {
      return false;
    }
    if (state.statusFilter && task.status !== state.statusFilter) {
      return false;
    }
    if (state.priorityFilter && task.priority !== state.priorityFilter) {
      return false;
    }
    if (query) {
      const hay = `${task.title} ${task.description || ""}`.toLowerCase();
      if (!hay.includes(query)) {
        return false;
      }
    }
    return true;
  });
}

function renderProjectsSidebar() {
  const totalCount = state.projects.reduce((acc, p) => acc + (p.tasks_count || 0), 0);
  el.totalTasksBadge.textContent = String(totalCount);
  el.allProjectsBtn.classList.toggle("active", state.selectedProjectId === null);

  el.projectsList.replaceChildren();
  for (const project of state.projects) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `project-item${state.selectedProjectId === project.id ? " active" : ""}`;
    btn.addEventListener("click", () => {
      state.selectedProjectId = project.id;
      renderAll();
    });

    const nameSpan = document.createElement("span");
    nameSpan.className = "project-name";
    nameSpan.textContent = project.name;

    const countSpan = document.createElement("span");
    countSpan.className = "count-pill";
    countSpan.textContent = String(project.tasks_count || 0);

    btn.append(nameSpan, countSpan);
    el.projectsList.appendChild(btn);
  }
}

function renderContextHeader() {
  const project = state.projects.find((p) => p.id === state.selectedProjectId) || null;
  const scopedTasks =
    project === null
      ? state.tasks
      : state.tasks.filter((t) => t.project_id === project.id);

  if (project === null) {
    el.activeTitle.textContent = "Все задачи";
    el.activeDescription.textContent =
      state.projects.length === 0
        ? "Создайте свой первый проект слева, чтобы добавлять задачи."
        : "Отображаются задачи по всем проектам. Выберите проект слева для фильтрации.";
    el.editProjectBtn.classList.add("hidden");
    el.deleteProjectBtn.classList.add("hidden");
  } else {
    el.activeTitle.textContent = project.name;
    el.activeDescription.textContent = project.description || "Описание проекта не указано.";
    el.editProjectBtn.classList.remove("hidden");
    el.deleteProjectBtn.classList.remove("hidden");
  }

  el.activeCountPill.textContent = `${scopedTasks.length} задач`;
  el.statTotal.textContent = String(scopedTasks.length);
  el.statTodo.textContent = String(scopedTasks.filter((t) => t.status === "todo").length);
  el.statProgress.textContent = String(
    scopedTasks.filter((t) => t.status === "in_progress").length
  );
  el.statDone.textContent = String(scopedTasks.filter((t) => t.status === "done").length);
}

function renderTasksList() {
  const projectMap = new Map(state.projects.map((p) => [p.id, p.name]));
  const tasks = getVisibleTasks();
  el.tasksContainer.replaceChildren();

  if (tasks.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";

    const h3 = document.createElement("h3");
    h3.textContent =
      state.projects.length === 0 ? "Пока нет ни одного проекта" : "Задачи не найдены";

    const p = document.createElement("p");
    p.textContent =
      state.projects.length === 0
        ? "Нажмите «+ Проект», чтобы создать первый проект и начать работу."
        : "Попробуйте изменить фильтры или создайте новую задачу.";

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-primary btn-sm";
    if (state.projects.length === 0) {
      btn.textContent = "+ Создать проект";
      btn.addEventListener("click", () => openProjectModal(null));
    } else {
      btn.textContent = "+ Добавить задачу";
      btn.addEventListener("click", () => openTaskModal(null));
    }

    empty.append(h3, p, btn);
    el.tasksContainer.appendChild(empty);
    return;
  }

  for (const task of tasks) {
    const card = document.createElement("article");
    card.className = "task-card";

    const main = document.createElement("div");
    main.className = "task-main";

    const topRow = document.createElement("div");
    topRow.className = "task-top-row";

    const title = document.createElement("h3");
    title.className = `task-title${task.status === "done" ? " task-title-done" : ""}`;
    title.textContent = task.title;

    const projBadge = document.createElement("span");
    projBadge.className = "badge badge-project";
    projBadge.textContent = projectMap.get(task.project_id) || `Проект #${task.project_id}`;

    const prioBadge = document.createElement("span");
    prioBadge.className = `badge badge-priority-${task.priority}`;
    prioBadge.textContent = PRIORITY_LABELS[task.priority] || task.priority;

    topRow.append(title, projBadge, prioBadge);
    main.appendChild(topRow);

    if (task.description) {
      const desc = document.createElement("p");
      desc.className = "task-desc";
      desc.textContent = task.description;
      main.appendChild(desc);
    }

    const meta = document.createElement("div");
    meta.className = "task-meta";
    const idSpan = document.createElement("span");
    idSpan.textContent = `ID #${task.id}`;
    const dateSpan = document.createElement("span");
    dateSpan.textContent = `Обновлено: ${new Date(task.updated_at).toLocaleString("ru-RU")}`;
    meta.append(idSpan, dateSpan);
    main.appendChild(meta);

    const controls = document.createElement("div");
    controls.className = "task-controls";

    const statusSelect = document.createElement("select");
    statusSelect.className = "select-input status-select";
    statusSelect.setAttribute("aria-label", "Статус задачи");
    for (const [val, label] of Object.entries(STATUS_LABELS)) {
      const opt = document.createElement("option");
      opt.value = val;
      opt.textContent = label;
      opt.selected = task.status === val;
      statusSelect.appendChild(opt);
    }
    statusSelect.addEventListener("change", async (event) => {
      const newStatus = event.target.value;
      try {
        await apiRequest(`/tasks/${task.id}`, {
          method: "PATCH",
          body: JSON.stringify({ status: newStatus }),
        });
        showToast(`Статус обновлён: ${STATUS_LABELS[newStatus]}`);
        await loadData();
      } catch (err) {
        showToast(err.message, "error");
        statusSelect.value = task.status;
      }
    });

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn-secondary btn-sm";
    editBtn.textContent = "Изменить";
    editBtn.addEventListener("click", () => openTaskModal(task));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger-outline btn-sm";
    delBtn.textContent = "Удалить";
    delBtn.addEventListener("click", () => handleDeleteTask(task));

    controls.append(statusSelect, editBtn, delBtn);
    card.append(main, controls);
    el.tasksContainer.appendChild(card);
  }
}

function renderAll() {
  renderProjectsSidebar();
  renderContextHeader();
  renderTasksList();
}

function openModal(modal) {
  modal.classList.remove("hidden");
}

function closeModal(modalId) {
  document.getElementById(modalId).classList.add("hidden");
}

function openProjectModal(project = null) {
  el.projectFormError.classList.add("hidden");
  el.projectFormError.textContent = "";

  if (project) {
    el.projectModalTitle.textContent = "Редактировать проект";
    el.projectIdField.value = String(project.id);
    el.projectNameField.value = project.name;
    el.projectDescField.value = project.description || "";
  } else {
    el.projectModalTitle.textContent = "Новый проект";
    el.projectIdField.value = "";
    el.projectNameField.value = "";
    el.projectDescField.value = "";
  }

  openModal(el.projectModal);
  el.projectNameField.focus();
}

function openTaskModal(task = null) {
  if (state.projects.length === 0) {
    showToast("Сначала создайте хотя бы один проект", "error");
    openProjectModal(null);
    return;
  }

  el.taskFormError.classList.add("hidden");
  el.taskFormError.textContent = "";

  el.taskProjectField.replaceChildren();
  for (const proj of state.projects) {
    const opt = document.createElement("option");
    opt.value = String(proj.id);
    opt.textContent = proj.name;
    el.taskProjectField.appendChild(opt);
  }

  if (task) {
    el.taskModalTitle.textContent = `Редактировать задачу #${task.id}`;
    el.taskIdField.value = String(task.id);
    el.taskProjectField.value = String(task.project_id);
    el.taskTitleField.value = task.title;
    el.taskStatusField.value = task.status;
    el.taskPriorityField.value = task.priority;
    el.taskDescField.value = task.description || "";
  } else {
    el.taskModalTitle.textContent = "Новая задача";
    el.taskIdField.value = "";
    el.taskProjectField.value = String(state.selectedProjectId || state.projects[0].id);
    el.taskTitleField.value = "";
    el.taskStatusField.value = "todo";
    el.taskPriorityField.value = "medium";
    el.taskDescField.value = "";
  }

  openModal(el.taskModal);
  el.taskTitleField.focus();
}

async function handleProjectSubmit(event) {
  event.preventDefault();
  el.projectFormError.classList.add("hidden");

  const projectId = el.projectIdField.value;
  const payload = {
    name: el.projectNameField.value,
    description: el.projectDescField.value || null,
  };

  try {
    if (projectId) {
      await apiRequest(`/projects/${projectId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      showToast("Проект обновлён");
    } else {
      const created = await apiRequest("/projects", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.selectedProjectId = created.id;
      showToast(`Проект «${created.name}» создан`);
    }
    closeModal("project-modal");
    await loadData();
  } catch (err) {
    el.projectFormError.textContent = err.message;
    el.projectFormError.classList.remove("hidden");
  }
}

async function handleTaskSubmit(event) {
  event.preventDefault();
  el.taskFormError.classList.add("hidden");

  const taskId = el.taskIdField.value;
  const payload = {
    title: el.taskTitleField.value,
    description: el.taskDescField.value || null,
    status: el.taskStatusField.value,
    priority: el.taskPriorityField.value,
    project_id: Number(el.taskProjectField.value),
  };

  try {
    if (taskId) {
      await apiRequest(`/tasks/${taskId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showToast("Задача обновлена");
    } else {
      await apiRequest("/tasks", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast("Задача создана");
    }
    closeModal("task-modal");
    await loadData();
  } catch (err) {
    el.taskFormError.textContent = err.message;
    el.taskFormError.classList.remove("hidden");
  }
}

async function handleDeleteProject() {
  const project = state.projects.find((p) => p.id === state.selectedProjectId);
  if (!project) return;

  const confirmed = window.confirm(
    `Удалить проект «${project.name}» и все связанные с ним задачи (${project.tasks_count})?`
  );
  if (!confirmed) return;

  try {
    await apiRequest(`/projects/${project.id}`, { method: "DELETE" });
    state.selectedProjectId = null;
    showToast(`Проект «${project.name}» удалён`);
    await loadData();
  } catch (err) {
    showToast(err.message, "error");
  }
}

async function handleDeleteTask(task) {
  const confirmed = window.confirm(`Удалить задачу «${task.title}»?`);
  if (!confirmed) return;

  try {
    await apiRequest(`/tasks/${task.id}`, { method: "DELETE" });
    showToast("Задача удалена");
    await loadData();
  } catch (err) {
    showToast(err.message, "error");
  }
}

function bindEvents() {
  el.allProjectsBtn.addEventListener("click", () => {
    state.selectedProjectId = null;
    renderAll();
  });

  el.newProjectBtn.addEventListener("click", () => openProjectModal(null));
  el.editProjectBtn.addEventListener("click", () => {
    const project = state.projects.find((p) => p.id === state.selectedProjectId);
    if (project) openProjectModal(project);
  });
  el.deleteProjectBtn.addEventListener("click", handleDeleteProject);
  el.newTaskBtn.addEventListener("click", () => openTaskModal(null));

  el.projectForm.addEventListener("submit", handleProjectSubmit);
  el.taskForm.addEventListener("submit", handleTaskSubmit);

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  [el.projectModal, el.taskModal].forEach((backdrop) => {
    backdrop.addEventListener("click", (event) => {
      if (event.target === backdrop) {
        backdrop.classList.add("hidden");
      }
    });
  });

  document.querySelectorAll(".tab-btn").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      state.statusFilter = tab.dataset.status;
      renderTasksList();
    });
  });

  el.priorityFilter.addEventListener("change", (event) => {
    state.priorityFilter = event.target.value;
    renderTasksList();
  });

  el.searchInput.addEventListener("input", (event) => {
    state.searchQuery = event.target.value;
    renderTasksList();
  });

  el.toggleLogBtn.addEventListener("click", () => {
    el.httpLogPanel.classList.toggle("hidden");
  });

  el.closeLogBtn.addEventListener("click", () => {
    el.httpLogPanel.classList.add("hidden");
  });

  el.clearLogBtn.addEventListener("click", () => {
    state.httpLogs = [];
    renderHttpLogs();
  });
}

async function init() {
  bindEvents();
  renderHttpLogs();
  await checkHealth();
  try {
    await loadData();
  } catch (err) {
    showToast(`Ошибка загрузки данных: ${err.message}`, "error");
  }
}

init();
