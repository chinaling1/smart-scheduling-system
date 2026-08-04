/* 智能排课系统 — 前端应用逻辑 v2.0 */

const API = '/api';
let schedulingPollTimer = null;
let cachedTimeslots = []; // 缓存时间段数据，用于教师不排课网格

// 预定义科目列表（用户只能从列表中选择）
const PREDEFINED_SUBJECTS = [
    '语文', '数学', '英语', '物理', '化学', '生物',
    '历史', '地理', '政治', '体育', '音乐', '美术',
    '计算机', 'Python', '数据库', '数据结构', '人工智能',
    '法律', '心理学', '经济学', '管理学', '统计学',
    '通用技术', '综合实践', '劳动教育'
];

// ─── 科目标签选择 ───

function renderSubjectTags(selected = []) {
    const container = document.getElementById('teacher-subjects-tags');
    if (!container) return;
    container.innerHTML = '';
    PREDEFINED_SUBJECTS.forEach(subj => {
        const tag = document.createElement('span');
        tag.className = 'subject-tag' + (selected.includes(subj) ? ' selected' : '');
        tag.textContent = subj;
        tag.dataset.value = subj;
        tag.onclick = () => tag.classList.toggle('selected');
        container.appendChild(tag);
    });
}

function getSelectedSubjects() {
    return Array.from(document.querySelectorAll('#teacher-subjects-tags .subject-tag.selected'))
        .map(t => t.dataset.value);
}

// ─── 不排课时间段网格 ───

async function ensureTimeslotsCached() {
    if (cachedTimeslots.length === 0) {
        try { cachedTimeslots = await fetchJSON(`${API}/timeslots`); }
        catch { cachedTimeslots = []; }
    }
    return cachedTimeslots;
}

async function renderUnavailableSlotsGrid(selectedIds = []) {
    const container = document.getElementById('teacher-unavailable-slots');
    if (!container) return;
    const timeslots = await ensureTimeslotsCached();
    if (timeslots.length === 0) {
        container.innerHTML = '<p style="color:var(--text-muted);padding:12px">请先在"时间段"页面初始化时间段</p>';
        return;
    }
    const days = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
    // 找出有哪些天和最大节次
    const daySet = [...new Set(timeslots.map(t => t.day_of_week))].sort();
    const maxPeriod = Math.max(...timeslots.map(t => t.period));
    const selectedSet = new Set(selectedIds);

    let html = '<table><thead><tr><th>节次</th>';
    daySet.forEach(d => html += `<th>${days[d]}</th>`);
    html += '</tr></thead><tbody>';
    for (let p = 1; p <= maxPeriod; p++) {
        html += `<tr><td class="row-label">第${p}节</td>`;
        daySet.forEach(d => {
            const ts = timeslots.find(t => t.day_of_week === d && t.period === p);
            if (ts) {
                const isSel = selectedSet.has(ts.id);
                html += `<td class="${isSel ? 'selected' : ''}" data-tsid="${ts.id}" onclick="toggleUnavailableSlot(this)" title="${days[d]} 第${p}节">不</td>`;
            } else {
                html += '<td style="background:#f5f5f5;cursor:default"></td>';
            }
        });
        html += '</tr>';
    }
    html += '</tbody></table>';
    container.innerHTML = html;
}

function toggleUnavailableSlot(td) {
    td.classList.toggle('selected');
}

function getSelectedUnavailableSlots() {
    return Array.from(document.querySelectorAll('#teacher-unavailable-slots td.selected'))
        .map(td => parseInt(td.dataset.tsid));
}

function formatUnavailableSlots(timeslotsVal, daysVal) {
    const slotIds = parseJSONArr(timeslotsVal);
    const dayArr = parseJSONArr(daysVal);
    const parts = [];
    if (dayArr.length) parts.push(dayArr.map(dayLabel).join('、') + '全天');
    if (slotIds.length) {
        // 尝试用缓存的时间段数据格式化
        const days = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
        const slotStrs = slotIds.map(id => {
            const ts = cachedTimeslots.find(t => t.id === id);
            if (ts) return `${days[ts.day_of_week]}${ts.period}节`;
            return `#${id}`;
        });
        parts.push(slotStrs.join('、'));
    }
    return parts.length ? parts.join('；') : '-';
}

// ─── 工具函数 ───

async function fetchJSON(url, options = {}) {
    const resp = await fetch(url, options);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || '请求失败');
    return data;
}

function showToast(msg, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = msg;
    toast.className = `toast ${type}`;
    toast.style.display = 'block';
    setTimeout(() => { toast.style.display = 'none'; }, 3000);
}

function dayLabel(num) {
    const days = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
    return days[num] || '-';
}

function parseJSONArr(val) {
    if (Array.isArray(val)) return val;
    if (typeof val === 'string' && val.trim()) {
        try { const parsed = JSON.parse(val); return Array.isArray(parsed) ? parsed : []; }
        catch { return []; }
    }
    return [];
}

function formatSubjects(val) {
    const arr = parseJSONArr(val);
    return arr.length ? arr.join('、') : '不限';
}

function formatUnavailableDays(val) {
    const arr = parseJSONArr(val);
    return arr.length ? arr.map(dayLabel).join('、') : '-';
}

function navigateTo(page) {
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.querySelector(`.nav-item[data-page="${page}"]`)?.classList.add('active');
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    document.getElementById(`page-${page}`)?.classList.add('active');
    if (page === 'dashboard') loadDashboard();
    if (page === 'timetable') loadTimetable();
}

document.querySelectorAll('.nav-item').forEach(item => {
    item.addEventListener('click', (e) => {
        e.preventDefault();
        navigateTo(item.dataset.page);
    });
});

// ─── 仪表盘 ───

async function loadDashboard() {
    try {
        const [teachers, courses, classrooms, classes, plans] = await Promise.all([
            fetchJSON(`${API}/teachers`), fetchJSON(`${API}/courses`),
            fetchJSON(`${API}/classrooms`), fetchJSON(`${API}/classes`),
            fetchJSON(`${API}/teaching-plans`),
        ]);
        document.getElementById('stat-teachers').textContent = teachers.length;
        document.getElementById('stat-courses').textContent = courses.length;
        document.getElementById('stat-classrooms').textContent = classrooms.length;
        document.getElementById('stat-classes').textContent = classes.length;
        document.getElementById('stat-plans').textContent = plans.length;
        try {
            const result = await fetchJSON(`${API}/scheduling/result`);
            document.getElementById('stat-schedules').textContent = result.schedule?.length || 0;
        } catch { document.getElementById('stat-schedules').textContent = '0'; }
    } catch (e) { showToast('加载数据失败: ' + e.message, 'error'); }
}

// ─── 教师 ───

async function loadTeachers() {
    try {
        await ensureTimeslotsCached();
        const teachers = await fetchJSON(`${API}/teachers`);
        const tbody = document.getElementById('teachers-tbody');
        tbody.innerHTML = teachers.map(t => `
            <tr>
                <td>${t.id}</td><td>${t.name}</td><td>${t.employee_id || '-'}</td>
                <td>${t.department || '-'}</td><td>${t.title || '-'}</td>
                <td>${formatSubjects(t.subjects)}</td>
                <td style="font-size:12px">${formatUnavailableSlots(t.unavailable_timeslots, t.unavailable_days)}</td>
                <td><button class="btn btn-sm btn-outline" onclick="editTeacher(${t.id})">编辑</button> <button class="btn btn-sm btn-danger" onclick="deleteTeacher(${t.id})">删除</button></td>
            </tr>`).join('') || '<tr><td colspan="8" class="empty-hint">暂无数据</td></tr>';
    } catch (e) { showToast('加载失败: ' + e.message, 'error'); }
}

function openModal(id) {
    document.getElementById('modal-overlay').style.display = 'flex';
    document.getElementById(id).style.display = 'flex';
    if (id === 'plan-modal') loadPlanOptions();
    if (id === 'teacher-modal') {
        document.getElementById('teacher-id').value = '';
        document.getElementById('teacher-modal-title').textContent = '添加教师';
        renderSubjectTags([]);
        document.querySelectorAll('#teacher-unavailable-days input[type="checkbox"]').forEach(cb => cb.checked = false);
        renderUnavailableSlotsGrid([]);
    }
}

function closeModal(id) {
    document.getElementById(id).style.display = 'none';
    document.getElementById('modal-overlay').style.display = 'none';
}

function closeModalOverlay(e) {
    if (e.target === document.getElementById('modal-overlay')) {
        document.querySelectorAll('.modal').forEach(m => m.style.display = 'none');
        document.getElementById('modal-overlay').style.display = 'none';
    }
}

function editTeacher(id) {
    fetchJSON(`${API}/teachers/${id}`).then(async t => {
        document.getElementById('teacher-id').value = t.id;
        document.getElementById('teacher-name').value = t.name;
        document.getElementById('teacher-employee-id').value = t.employee_id || '';
        document.getElementById('teacher-department').value = t.department || '';
        document.getElementById('teacher-title').value = t.title || '';
        renderSubjectTags(parseJSONArr(t.subjects));
        const unavailDays = parseJSONArr(t.unavailable_days);
        document.querySelectorAll('#teacher-unavailable-days input[type="checkbox"]').forEach(cb => {
            cb.checked = unavailDays.includes(parseInt(cb.value));
        });
        await renderUnavailableSlotsGrid(parseJSONArr(t.unavailable_timeslots));
        document.getElementById('teacher-modal-title').textContent = '编辑教师';
        openModal('teacher-modal');
    });
}

async function saveTeacher() {
    const id = document.getElementById('teacher-id').value;
    const empId = document.getElementById('teacher-employee-id').value.trim();
    const subjectsArr = getSelectedSubjects();
    const unavailDays = Array.from(document.querySelectorAll('#teacher-unavailable-days input[type="checkbox"]:checked'))
        .map(cb => parseInt(cb.value));
    const unavailSlots = getSelectedUnavailableSlots();
    const data = {
        name: document.getElementById('teacher-name').value,
        employee_id: empId || null,
        department: document.getElementById('teacher-department').value || null,
        title: document.getElementById('teacher-title').value || null,
        subjects: subjectsArr.length ? JSON.stringify(subjectsArr) : null,
        unavailable_days: unavailDays.length ? JSON.stringify(unavailDays) : null,
        unavailable_timeslots: unavailSlots.length ? JSON.stringify(unavailSlots) : null,
    };
    try {
        if (id) await fetchJSON(`${API}/teachers/${id}`, { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        else await fetchJSON(`${API}/teachers`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        showToast('保存成功', 'success');
        closeModal('teacher-modal');
        loadTeachers();
    } catch (e) { showToast('保存失败: ' + e.message, 'error'); }
}

async function deleteTeacher(id) {
    if (!confirm('确认删除?')) return;
    try { await fetchJSON(`${API}/teachers/${id}`, { method: 'DELETE' }); showToast('删除成功', 'success'); loadTeachers(); }
    catch (e) { showToast('删除失败: ' + e.message, 'error'); }
}

// ─── 课程 ───

async function loadCourses() {
    try {
        const courses = await fetchJSON(`${API}/courses`);
        document.getElementById('courses-tbody').innerHTML = courses.map(c => `
            <tr><td>${c.id}</td><td>${c.name}</td><td>${c.code || '-'}</td>
            <td>${c.course_type}</td>
            <td><span style="display:inline-block;width:16px;height:16px;background:${c.color};border-radius:3px;vertical-align:middle"></span> ${c.color}</td>
            <td><button class="btn btn-sm btn-outline" onclick="editCourse(${c.id})">编辑</button> <button class="btn btn-sm btn-danger" onclick="deleteEntity('courses',${c.id})">删除</button></td></tr>`).join('') || '<tr><td colspan="6" class="empty-hint">暂无数据</td></tr>';
    } catch (e) { showToast('加载失败', 'error'); }
}

function editCourse(id) {
    fetchJSON(`${API}/courses/${id}`).then(c => {
        document.getElementById('course-id').value = c.id;
        document.getElementById('course-name').value = c.name;
        document.getElementById('course-code').value = c.code || '';
        document.getElementById('course-type').value = c.course_type;
        document.getElementById('course-color').value = c.color;
        document.getElementById('course-modal-title').textContent = '编辑课程';
        openModal('course-modal');
    });
}

async function saveCourse() {
    const id = document.getElementById('course-id').value;
    const codeVal = document.getElementById('course-code').value.trim();
    const data = {
        name: document.getElementById('course-name').value,
        code: codeVal || null,
        course_type: document.getElementById('course-type').value,
        color: document.getElementById('course-color').value,
    };
    try {
        if (id) await fetchJSON(`${API}/courses/${id}`, { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        else await fetchJSON(`${API}/courses`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        showToast('保存成功', 'success'); closeModal('course-modal'); loadCourses();
    } catch (e) { showToast('保存失败: ' + e.message, 'error'); }
}

// ─── 教室 ───

async function loadClassrooms() {
    try {
        const rooms = await fetchJSON(`${API}/classrooms`);
        document.getElementById('classrooms-tbody').innerHTML = rooms.map(r => `
            <tr><td>${r.id}</td><td>${r.name}</td><td>${r.building || '-'}</td>
            <td>${r.capacity}</td><td>${r.room_type}</td>
            <td><button class="btn btn-sm btn-outline" onclick="editClassroom(${r.id})">编辑</button> <button class="btn btn-sm btn-danger" onclick="deleteEntity('classrooms',${r.id})">删除</button></td></tr>`).join('') || '<tr><td colspan="6" class="empty-hint">暂无数据</td></tr>';
    } catch (e) { showToast('加载失败', 'error'); }
}

function editClassroom(id) {
    fetchJSON(`${API}/classrooms/${id}`).then(r => {
        document.getElementById('classroom-id').value = r.id;
        document.getElementById('classroom-name').value = r.name;
        document.getElementById('classroom-building').value = r.building || '';
        document.getElementById('classroom-capacity').value = r.capacity;
        document.getElementById('classroom-type').value = r.room_type;
        document.getElementById('classroom-modal-title').textContent = '编辑教室';
        openModal('classroom-modal');
    });
}

async function saveClassroom() {
    const id = document.getElementById('classroom-id').value;
    const data = {
        name: document.getElementById('classroom-name').value,
        building: document.getElementById('classroom-building').value || null,
        capacity: parseInt(document.getElementById('classroom-capacity').value),
        room_type: document.getElementById('classroom-type').value,
    };
    try {
        if (id) await fetchJSON(`${API}/classrooms/${id}`, { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        else await fetchJSON(`${API}/classrooms`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        showToast('保存成功', 'success'); closeModal('classroom-modal'); loadClassrooms();
    } catch (e) { showToast('保存失败: ' + e.message, 'error'); }
}

// ─── 班级 ───

async function loadClasses() {
    try {
        const classes = await fetchJSON(`${API}/classes`);
        document.getElementById('classes-tbody').innerHTML = classes.map(c => `
            <tr><td>${c.id}</td><td>${c.name}</td><td>${c.grade || '-'}</td>
            <td>${c.student_count}</td>
            <td><button class="btn btn-sm btn-outline" onclick="editClass(${c.id})">编辑</button> <button class="btn btn-sm btn-danger" onclick="deleteEntity('classes',${c.id})">删除</button></td></tr>`).join('') || '<tr><td colspan="5" class="empty-hint">暂无数据</td></tr>';
    } catch (e) { showToast('加载失败', 'error'); }
}

function editClass(id) {
    fetchJSON(`${API}/classes/${id}`).then(c => {
        document.getElementById('class-id').value = c.id;
        document.getElementById('class-name').value = c.name;
        document.getElementById('class-grade').value = c.grade || '';
        document.getElementById('class-count').value = c.student_count;
        document.getElementById('class-modal-title').textContent = '编辑班级';
        openModal('class-modal');
    });
}

async function saveClass() {
    const id = document.getElementById('class-id').value;
    const data = {
        name: document.getElementById('class-name').value,
        grade: document.getElementById('class-grade').value || null,
        student_count: parseInt(document.getElementById('class-count').value),
    };
    try {
        if (id) await fetchJSON(`${API}/classes/${id}`, { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        else await fetchJSON(`${API}/classes`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        showToast('保存成功', 'success'); closeModal('class-modal'); loadClasses();
    } catch (e) { showToast('保存失败: ' + e.message, 'error'); }
}

// ─── 通用删除 ───

async function deleteEntity(endpoint, id) {
    if (!confirm('确认删除?')) return;
    try { await fetchJSON(`${API}/${endpoint}/${id}`, { method: 'DELETE' }); showToast('删除成功', 'success');
        if (endpoint === 'courses') loadCourses();
        if (endpoint === 'classrooms') loadClassrooms();
        if (endpoint === 'classes') loadClasses();
    } catch (e) { showToast('删除失败: ' + e.message, 'error'); }
}

// ─── 教学计划 ───

async function loadPlans() {
    try {
        const plans = await fetchJSON(`${API}/teaching-plans`);
        document.getElementById('plans-tbody').innerHTML = plans.map(p => `
            <tr><td>${p.id}</td><td>${p.course_name}</td><td>${p.teacher_name}</td>
            <td>${p.class_name}</td><td>${p.weekly_hours}</td><td>${p.semester}</td>
            <td>${p.required_room_type || '无'}</td>
            <td><button class="btn btn-sm btn-outline" onclick="editPlan(${p.id})">编辑</button> <button class="btn btn-sm btn-danger" onclick="deletePlan(${p.id})">删除</button></td></tr>`).join('') || '<tr><td colspan="8" class="empty-hint">暂无数据</td></tr>';
    } catch (e) { showToast('加载失败', 'error'); }
}

async function loadPlanOptions() {
    try {
        const [courses, teachers, classes] = await Promise.all([
            fetchJSON(`${API}/courses`), fetchJSON(`${API}/teachers`), fetchJSON(`${API}/classes`),
        ]);
        document.getElementById('plan-course').innerHTML = courses.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
        document.getElementById('plan-teacher').innerHTML = teachers.map(t => `<option value="${t.id}">${t.name}</option>`).join('');
        document.getElementById('plan-class').innerHTML = classes.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
    } catch (e) { showToast('加载选项失败', 'error'); }
}

async function editPlan(id) {
    try {
        await loadPlanOptions();
        const plans = await fetchJSON(`${API}/teaching-plans`);
        const p = plans.find(x => x.id === id);
        if (!p) return;
        document.getElementById('plan-id').value = p.id;
        document.getElementById('plan-course').value = p.course_id;
        document.getElementById('plan-teacher').value = p.teacher_id;
        document.getElementById('plan-class').value = p.class_id;
        document.getElementById('plan-hours').value = p.weekly_hours;
        document.getElementById('plan-semester').value = p.semester;
        if (p.required_room_type) document.getElementById('plan-room-type').value = p.required_room_type;
        document.getElementById('plan-consecutive').checked = p.consecutive;
        document.getElementById('plan-modal-title').textContent = '编辑教学计划';
        openModal('plan-modal');
    } catch (e) { showToast('加载失败', 'error'); }
}

async function savePlan() {
    const id = document.getElementById('plan-id').value;
    const data = {
        course_id: parseInt(document.getElementById('plan-course').value),
        teacher_id: parseInt(document.getElementById('plan-teacher').value),
        class_id: parseInt(document.getElementById('plan-class').value),
        weekly_hours: parseInt(document.getElementById('plan-hours').value),
        semester: document.getElementById('plan-semester').value,
        required_room_type: document.getElementById('plan-room-type').value || null,
        consecutive: document.getElementById('plan-consecutive').checked,
    };
    try {
        if (id) await fetchJSON(`${API}/teaching-plans/${id}`, { method: 'PUT', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        else await fetchJSON(`${API}/teaching-plans`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        showToast('保存成功', 'success'); closeModal('plan-modal'); loadPlans();
    } catch (e) { showToast('保存失败: ' + e.message, 'error'); }
}

async function deletePlan(id) {
    if (!confirm('确认删除?')) return;
    try { await fetchJSON(`${API}/teaching-plans/${id}`, { method: 'DELETE' }); showToast('删除成功', 'success'); loadPlans(); }
    catch (e) { showToast('删除失败: ' + e.message, 'error'); }
}

// ─── 时间段 ───

async function loadTimeslots() {
    try {
        const ts = await fetchJSON(`${API}/timeslots`);
        const days = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
        document.getElementById('timeslots-tbody').innerHTML = ts.map(t => `
            <tr><td>${t.id}</td><td>${days[t.day_of_week]}</td><td>第${t.period}节</td>
            <td>${t.start_time || '-'}</td><td>${t.end_time || '-'}</td>
            <td>${t.is_morning ? '上午' : '下午'}</td>
            <td>${t.is_available ? '<span class="badge badge-success">可用</span>' : '<span class="badge badge-warning">禁用</span>'}</td>
            <td><button class="btn btn-sm btn-outline" onclick="toggleTimeslot(${t.id})">${t.is_available ? '禁用' : '启用'}</button> <button class="btn btn-sm btn-danger" onclick="deleteTimeslot(${t.id})">删除</button></td></tr>`).join('') || '<tr><td colspan="8" class="empty-hint">暂无数据</td></tr>';
    } catch (e) { showToast('加载失败', 'error'); }
}

async function initCustomTimeslots() {
    const days = parseInt(document.getElementById('ts-days').value);
    const periods = parseInt(document.getElementById('ts-periods').value);
    const morning = parseInt(document.getElementById('ts-morning').value);
    if (!confirm(`将清空现有时间段并重新初始化（${days}天，每天${periods}节）。继续？`)) return;
    try {
        const body = { days: Array.from({length: days}, (_, i) => i + 1), periods_per_day: periods, morning_count: morning };
        const r = await fetchJSON(`${API}/timeslots/init-custom`, {
            method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
        });
        showToast(r.message, 'success');
        cachedTimeslots = []; // 清除缓存，下次加载时重新获取
        loadTimeslots();
    } catch (e) { showToast('初始化失败: ' + e.message, 'error'); }
}

async function toggleTimeslot(id) {
    try { await fetchJSON(`${API}/timeslots/${id}/toggle-available`, { method: 'PUT' }); cachedTimeslots = []; loadTimeslots(); }
    catch (e) { showToast('操作失败', 'error'); }
}

async function deleteTimeslot(id) {
    if (!confirm('确认删除?')) return;
    try { await fetchJSON(`${API}/timeslots/${id}`, { method: 'DELETE' }); showToast('删除成功', 'success'); cachedTimeslots = []; loadTimeslots(); }
    catch (e) { showToast('删除失败', 'error'); }
}

// ─── 智能排课 ───

function toggleAdvancedConfig() {
    const panel = document.getElementById('advanced-config');
    panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
}

async function triggerScheduling() {
    const data = {
        population_size: parseInt(document.getElementById('cfg-population').value),
        generations: parseInt(document.getElementById('cfg-generations').value),
        crossover_rate: parseFloat(document.getElementById('cfg-crossover').value),
        mutation_rate: parseFloat(document.getElementById('cfg-mutation').value),
        elite_count: parseInt(document.getElementById('cfg-elite').value),
    };
    try {
        const r = await fetchJSON(`${API}/scheduling/trigger`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(data) });
        showToast('排课已启动', 'success');
        document.getElementById('btn-trigger').style.display = 'none';
        document.getElementById('btn-cancel').style.display = 'inline-flex';
        document.getElementById('progress-section').style.display = 'block';
        pollSchedulingStatus();
    } catch (e) { showToast('启动失败: ' + e.message, 'error'); }
}

function pollSchedulingStatus() {
    if (schedulingPollTimer) clearInterval(schedulingPollTimer);
    schedulingPollTimer = setInterval(async () => {
        try {
            const status = await fetchJSON(`${API}/scheduling/status`);
            const pct = Math.round(status.progress || 0);
            document.getElementById('progress-bar').style.width = pct + '%';
            document.getElementById('progress-text').textContent = `${pct}% (${status.status})`;

            if (status.status === 'completed') {
                clearInterval(schedulingPollTimer);
                document.getElementById('btn-trigger').style.display = 'inline-flex';
                document.getElementById('btn-cancel').style.display = 'none';
                const result = await fetchJSON(`${API}/scheduling/result`);
                showSchedulingResult(status, result);
                showToast('排课完成!', 'success');
            } else if (status.status === 'failed') {
                clearInterval(schedulingPollTimer);
                document.getElementById('btn-trigger').style.display = 'inline-flex';
                document.getElementById('btn-cancel').style.display = 'none';
                showToast('排课失败: ' + status.error, 'error');
            }
        } catch (e) { /* 继续轮询 */ }
    }, 1000);
}

function showSchedulingResult(status, result) {
    const section = document.getElementById('result-section');
    section.style.display = 'block';
    const schedule = result.schedule || [];
    document.getElementById('result-stats').innerHTML = `
        <div class="result-stat-item"><div class="num" style="color:var(--success)">${schedule.length}</div><div class="label">排课总数</div></div>
        <div class="result-stat-item"><div class="num" style="color:var(--danger)">${status.hard_violations}</div><div class="label">硬约束违反</div></div>
        <div class="result-stat-item"><div class="num" style="color:var(--warning)">${status.soft_violations}</div><div class="label">软约束违反</div></div>
        <div class="result-stat-item"><div class="num" style="color:var(--primary)">${status.fitness?.toFixed(1) || '-'}</div><div class="label">适应度</div></div>`;
}

async function cancelScheduling() {
    try { await fetchJSON(`${API}/scheduling/cancel`, { method: 'POST' }); showToast('取消中...', 'info'); }
    catch (e) { showToast('取消失败', 'error'); }
}

async function clearSchedule() {
    if (!confirm('确认清空所有排课结果?')) return;
    try { await fetchJSON(`${API}/scheduling/clear`, { method: 'DELETE' }); showToast('已清空', 'success'); document.getElementById('result-section').style.display = 'none'; }
    catch (e) { showToast('操作失败', 'error'); }
}

// ─── 课表 ───

async function loadTimetable() {
    const view = document.getElementById('timetable-view').value;
    const entitySelect = document.getElementById('timetable-entity');
    
    try {
        let entities = [];
        if (view === 'class') entities = await fetchJSON(`${API}/classes`);
        else if (view === 'teacher') entities = await fetchJSON(`${API}/teachers`);
        else if (view === 'room') entities = await fetchJSON(`${API}/classrooms`);
        const currentVal = entitySelect.value;
        entitySelect.innerHTML = entities.map(e => `<option value="${e.id}">${e.name}</option>`).join('');
        if (currentVal) entitySelect.value = currentVal;
    } catch (e) { return; }

    const entityId = entitySelect.value;
    if (!entityId) { document.getElementById('timetable-container').innerHTML = '<p class="empty-hint">请选择查看对象</p>'; return; }

    try {
        const resp = await fetchJSON(`${API}/scheduling/timetable?view=${view}&entity_id=${entityId}`);
        renderTimetable(resp.timetable || []);
    } catch (e) { document.getElementById('timetable-container').innerHTML = '<p class="empty-hint">暂无排课数据</p>'; }
}

function renderTimetable(timetable) {
    const days = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日'];
    // 动态检测最大星期和节次
    const daySet = new Set();
    const periodSet = new Set();
    timetable.forEach(item => {
        if (item.day_of_week > 0) daySet.add(item.day_of_week);
        if (item.period > 0) periodSet.add(item.period);
    });
    const activeDays = daySet.size > 0 ? [...daySet].sort() : [1, 2, 3, 4, 5];
    const maxPeriod = periodSet.size > 0 ? Math.max(...periodSet) : 8;
    const grid = {};
    timetable.forEach(item => {
        grid[`${item.day_of_week}-${item.period}`] = item;
    });

    let html = '<table class="timetable-grid"><thead><tr><th>节次</th>';
    activeDays.forEach(d => html += `<th>${days[d]}</th>`);
    html += '</tr></thead><tbody>';
    for (let p = 1; p <= maxPeriod; p++) {
        html += `<tr><td style="text-align:center;font-weight:600">第${p}节</td>`;
        activeDays.forEach(d => {
            const item = grid[`${d}-${p}`];
            if (item) {
                html += `<td><div class="timetable-cell" style="background:${item.course_color}" title="${item.teacher_name} / ${item.classroom_name}">
                    <div class="course-name">${item.course_name}</div>
                    <div class="course-info">${item.teacher_name}<br>${item.classroom_name || ''}</div></div></td>`;
            } else html += '<td></td>';
        });
        html += '</tr>';
    }
    html += '</tbody></table>';
    document.getElementById('timetable-container').innerHTML = html;
}

// ─── 导入导出 ───

function exportData(type) {
    const urls = { teachers: `${API}/export/teachers/csv`, courses: `${API}/export/courses/csv`, schedule: `${API}/export/schedule/json` };
    window.open(urls[type], '_blank');
}

function exportExcel(type) {
    const urls = {
        schedule: `${API}/export/schedule/excel`,
        teachers: `${API}/export/teachers/excel`,
        courses: `${API}/export/courses/excel`,
    };
    window.open(urls[type], '_blank');
}

function exportCurrentTimetable() {
    const view = document.getElementById('timetable-view').value;
    const entityId = document.getElementById('timetable-entity').value;
    if (!entityId) { showToast('请先选择查看对象', 'error'); return; }
    window.open(`${API}/export/schedule/excel?view=${view}&entity_id=${entityId}`, '_blank');
}

async function smartImportData() {
    const fileInput = document.getElementById('import-file');
    const entity = document.getElementById('import-entity').value;
    const resultDiv = document.getElementById('import-result');
    if (!fileInput.files[0]) { showToast('请选择文件', 'error'); return; }

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    resultDiv.innerHTML = '<span style="color:var(--text-muted)">导入中...</span>';

    try {
        const resp = await fetch(`${API}/export/import/${entity}`, { method: 'POST', body: formData });
        const data = await resp.json();
        if (!resp.ok) {
            resultDiv.innerHTML = `<span style="color:var(--danger)">导入失败: ${data.detail || JSON.stringify(data.detail)}</span>`;
            showToast('导入失败', 'error');
            return;
        }
        const errCount = data.errors?.length || 0;
        resultDiv.innerHTML = `
            <div style="color:var(--success);font-size:13px">
                ✅ 成功导入 ${data.imported} 条 / 共 ${data.total_rows} 行
                ${errCount > 0 ? `<br><span style="color:var(--warning)">⚠️ ${errCount} 行有误:</span>` : ''}
            </div>
            ${errCount > 0 ? `<div style="color:var(--danger);font-size:12px;margin-top:4px;max-height:100px;overflow-y:auto">${data.errors.map(e => `<div>${e}</div>`).join('')}</div>` : ''}
        `;
        showToast(`导入成功: ${data.imported}条`, 'success');
        loadDashboard();
    } catch (e) {
        resultDiv.innerHTML = `<span style="color:var(--danger)">导入失败: ${e.message}</span>`;
        showToast('导入失败', 'error');
    }
}

async function importOldTimetable() {
    const fileInput = document.getElementById('timetable-file');
    const className = document.getElementById('timetable-class-name').value.trim() || '导入班级';
    const resultDiv = document.getElementById('timetable-import-result');
    if (!fileInput.files[0]) { showToast('请选择Excel文件', 'error'); return; }

    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    resultDiv.innerHTML = '<span style="color:var(--text-muted)">导入中...</span>';

    try {
        const resp = await fetch(`${API}/export/import-timetable?class_name=${encodeURIComponent(className)}`, { method: 'POST', body: formData });
        const data = await resp.json();
        if (!resp.ok) {
            resultDiv.innerHTML = `<span style="color:var(--danger)">导入失败: ${data.detail || JSON.stringify(data.detail)}</span>`;
            showToast('导入失败', 'error');
            return;
        }
        const d = data.details || {};
        resultDiv.innerHTML = `
            <div style="color:var(--success);font-size:13px">
                ✅ 导入成功！共解析 ${data.imported} 个课程安排<br>
                新增: 教师${d.teachers || 0} / 课程${d.courses || 0} / 教室${d.classrooms || 0} / 计划${d.plans || 0} / 排课${d.schedules || 0}
            </div>
        `;
        showToast(`旧课表导入成功: ${data.imported}条`, 'success');
        loadDashboard();
    } catch (e) {
        resultDiv.innerHTML = `<span style="color:var(--danger)">导入失败: ${e.message}</span>`;
        showToast('导入失败', 'error');
    }
}

function downloadTpl(entity, fmt) {
    window.open(`${API}/export/template/${entity}?fmt=${fmt}`, '_blank');
}

async function loadSampleData() {
    if (!confirm('将加载示例数据（5名教师、6门课程、5间教室、3个班级、10条教学计划、40个时间段）。已有数据不会重复添加。继续？')) return;
    try {
        const resp = await fetchJSON(`${API}/export/sample-data`, { method: 'POST' });
        const d = resp.details;
        showToast(`加载成功: 教师${d.teachers} 课程${d.courses} 教室${d.classrooms} 班级${d.classes} 计划${d.teaching_plans} 时间段${d.timeslots}`, 'success');
        loadDashboard();
    } catch (e) { showToast('加载失败: ' + e.message, 'error'); }
}

// ─── 页面切换时自动加载数据 ───

const pageLoaders = {
    teachers: loadTeachers, courses: loadCourses, classrooms: loadClassrooms,
    classes: loadClasses, plans: loadPlans, timeslots: loadTimeslots,
};

const originalNavigate = navigateTo;
navigateTo = function(page) {
    originalNavigate(page);
    if (pageLoaders[page]) pageLoaders[page]();
};

// ─── 初始化 ───

window.addEventListener('DOMContentLoaded', () => {
    renderSubjectTags([]);
    loadDashboard();
    // 重置模态框标题
    document.querySelectorAll('.modal').forEach(m => {
        const titleId = m.id.replace('-modal', '-modal-title');
        const titleEl = document.getElementById(titleId);
        if (titleEl) titleEl.dataset.default = titleEl.textContent;
    });
});

// 重置模态框
document.querySelectorAll('[onclick^="openModal"]').forEach(btn => {
    btn.addEventListener('click', () => {
        const modalId = btn.getAttribute('onclick').match(/'([^']+)'/)[1];
        const titleEl = document.getElementById(`${modalId}-title`);
        if (titleEl && titleEl.dataset.default) titleEl.textContent = titleEl.dataset.default;
        document.querySelectorAll(`#${modalId} input[type="text"], #${modalId} input[type="number"], #${modalId} input[type="hidden"]`).forEach(i => { if (i.type !== 'hidden') i.value = ''; else i.value = ''; });
        document.querySelectorAll(`#${modalId} input[type="checkbox"]`).forEach(cb => { cb.checked = false; });
    });
});
