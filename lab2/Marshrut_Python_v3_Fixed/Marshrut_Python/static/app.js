/* «Маршрут». Веб-интерфейс повторяет макеты из задания, работает с Python API. */
'use strict';
const $=sel=>document.querySelector(sel);
const state={user:null,view:'login',filter:'Все',search:'',tracking:'',points:[],roles:[],permissions:[],parcel:null};
const labels={'parcels':'Посылки','deliveries':'Курьерские доставки','employees':'Сотрудники','points':'Логистические пункты'};
const statuses=['Принята','На складе','В пути','Передана курьеру','Доставлена'];
const permsLabels={'parcels.read':'Просмотр посылок','parcels.create':'Создание отправлений','parcels.move':'Регистрация перемещений','parcels.assign':'Назначение курьера','deliveries.read':'Просмотр доставок','deliveries.complete':'Завершение доставки','employees.manage':'Управление сотрудниками','points.manage':'Управление пунктами','roles.manage':'Управление ролями'};
function h(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function fdate(v){if(!v)return '—';const d=new Date(v);return Number.isNaN(d.getTime())?h(v):d.toLocaleDateString('ru-RU',{day:'2-digit',month:'2-digit'})+' · '+d.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'});}
function ffull(v){return v?new Date(v).toLocaleDateString('ru-RU')+' в '+new Date(v).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'}):'—';}
function can(code){return !!state.user?.permissions?.includes(code);}
function initials(name){return String(name||'').trim().split(/\s+/).slice(0,2).map(v=>v.slice(0,1)).join('').toUpperCase();}
function statusBadge(s){const kind=({'Принята':'neutral','На складе':'warning','В пути':'info','Передана курьеру':'warning','Доставлена':'success'})[s]||'neutral';return `<span class="pill pill-${kind}">${h(s)}</span>`;}
function isPublic(){return ['login','track','track-result'].includes(state.view);}
async function api(path,opts={}){
  let res;
  try{res=await fetch(path,{headers:{'Content-Type':'application/json'},credentials:'same-origin',...opts,body:opts.body&&typeof opts.body!=='string'?JSON.stringify(opts.body):opts.body});}
  catch(e){throw Error('Не удалось связаться с локальным сервером');}
  let obj;try{obj=await res.json();}catch(e){throw Error('Ошибка ответа сервера');}
  if(!res.ok){if(res.status===401&&state.user){state.user=null;go('login');}throw Error(obj.error||`Ошибка ${res.status}`);}
  return obj;
}
function toast(message,error=false){const wrap=$('#toasts');const el=document.createElement('div');el.className='toast '+(error?'toast-error':'');el.textContent=message;wrap.append(el);setTimeout(()=>el.remove(),4500);}
function go(view){state.view=view;location.hash='#/'+view;render().catch(e=>toast(e.message,true));window.scrollTo(0,0);}
function brand(){return `<span class="brand-mark">L</span><span class="brand-name">Маршрут</span>`;}
function header(guest=false){return `<header class="topbar"><a href="#/${guest?'track':'parcels'}" data-go="${guest?'track':'parcels'}" class="brand">${brand()}</a>${guest?`<nav class="header-actions"><a data-go="track" href="#/track">Отследить</a><a data-go="login" href="#/login" class="muted">Вход сотрудника</a></nav>`:`<a class="user-panel" href="#/profile" data-go="profile"><span><b>${h(state.user?.name)}</b><small>${h(state.user?.role)}</small></span><span class="user-avatar">${h(initials(state.user?.name))}</span></a>`}</header>`;}
function shell(content,active){
 const nav=Object.entries(labels).map(([k,v])=>{
   const req={'parcels':'parcels.read','deliveries':'deliveries.read','employees':'employees.manage','points':'points.manage'}[k];
   let enabled=can(req);
   return enabled?`<a class="side-link ${active===k?'active':''}" href="#/${k}" data-go="${k}">${v}</a>`:`<span class="side-link disabled" title="Недоступно для вашей роли">${v}</span>`;
 }).join('');
 return `${header()}<div class="layout"><aside class="sidebar"><div class="side-caption">РАБОЧИЕ РАЗДЕЛЫ</div>${nav}<div class="sidebar-foot"><span>Доступ зависит от роли. · Версия 4.0</span><a href="#/login" data-action="logout">Выйти из системы <span aria-hidden="true">→</span></a></div></aside><main class="workspace"><div class="page-content">${content}</div></main></div>`;
}
function guest(content){return `${header(true)}<main class="public-workspace">${content}</main>`;}
function sectionTitle(title,subtitle='',actions=''){return `<div class="section-title"><div><h1>${h(title)}</h1>${subtitle?`<p>${h(subtitle)}</p>`:''}</div>${actions?`<div class="page-actions">${actions}</div>`:''}</div>`;}
function btn(label,goTo='',kind='dark'){return `<button type="button" class="btn btn-${kind}" ${goTo?`data-go="${goTo}"`:''}>${h(label)}</button>`;}
function summaryCard(title,note,value){return `<div class="metric-card"><div>${h(title)}</div><strong>${h(value)}</strong><small>${h(note)}</small></div>`;}
function field(label,name,value='',type='text',placeholder='',required=true){return `<label class="field"><span>${h(label)}</span><input name="${h(name)}" type="${h(type)}" value="${h(value)}" placeholder="${h(placeholder)}" ${required?'required':''}></label>`;}
function selectField(label,name,values,selected=''){return `<label class="field"><span>${h(label)}</span><select name="${h(name)}" required><option value="">Выберите</option>${values.map(item=>{const val=item.id??item.value??item;const txt=item.name??item.label??item;return `<option value="${h(val)}" ${String(val)===String(selected)?'selected':''}>${h(txt)}</option>`;}).join('')}</select></label>`;}
function getForm(form){return Object.fromEntries(new FormData(form).entries());}
function loginScreen(){return `<div class="login-layout"><aside class="login-hero"><div class="brand login-brand">${brand()}</div><div class="login-hero-text"><span class="overline">УЧЁТ И ОТСЛЕЖИВАНИЕ ПОСЫЛОК</span><h1>Каждое отправление<br>— под контролем!</h1><p>От приёмки в отделении до вручения получателю. Все события и пункты маршрута — в одной истории.</p></div></aside><main class="login-main"><div class="login-card"><h1>Вход для сотрудников</h1><p class="subtext">Используйте учётную запись, выданную администратором.</p><form id="login-form">${field('Логин','login','operator@logistica.by','email','name@logistica.by')}${field('Пароль','password','demo123','password','Пароль')}<p class="fine">Забыли пароль? Обратитесь к администратору.</p><button class="btn btn-dark btn-block" type="submit">Войти в систему</button></form><div class="horizontal-sep"></div><p class="login-note">Клиентам доступно отслеживание по номеру отправления</p><button class="btn btn-light btn-block" data-go="track">Отследить посылку без входа</button><p class="fine bottom-note">После входа набор разделов зависит от назначенной роли.</p><div class="demo-help">Демо-пароль для всех сотрудников: <b>demo123</b><br>Оператор: operator@logistica.by<br>Курьер: courier@logistica.by<br>Администратор: admin@logistica.by<br>Склад: warehouse@logistica.by</div></div></main></div>`;}
async function parcelList(){
 const [result,stats]=await Promise.all([api('/api/parcels?q='+encodeURIComponent(state.search)+'&status='+encodeURIComponent(state.filter)),api('/api/stats')]);
 const items=result.items;
 const filters=['Все','Принята','На складе','В пути','Передана курьеру','Доставлена'];
 const actions=can('parcels.create')?btn('Новое отправление','parcel-new'):'';
 return shell(`${sectionTitle('Отправления','Приёмка и контроль перемещения по логистическим пунктам',actions)}<div class="metric-grid">${summaryCard('В обработке','посылки во всех пунктах',stats.processing)}${summaryCard('В пути','актуальный статус',stats.transit)}${summaryCard('Доставлено','по сохранённым событиям',stats.delivered)}</div>
 <h2>Все отправления</h2><div class="filters-row"><label class="filter-search">Поиск<input id="parcel-search" value="${h(state.search)}" placeholder="Введите трек-номер или получателя"></label><div class="filter-pills">${filters.map(v=>`<button class="filter-pill ${state.filter===v?'selected':''}" data-filter="${h(v)}">${h(v)}</button>`).join('')}</div></div><div class="panel listing-panel"><div class="table-scroll"><table class="data-table"><thead><tr><th>ТРЕК-НОМЕР</th><th>ПОЛУЧАТЕЛЬ</th><th>МАРШРУТ</th><th>СТАТУС</th><th>ПОСЛЕДНЕЕ СОБЫТИЕ</th></tr></thead><tbody>${items.map(p=>`<tr class="clickrow" data-go="parcel/${h(p.tracking)}"><td><b>${h(p.tracking)}</b></td><td>${h(p.recipient_name)}</td><td>${h(p.origin_name.split(' · ')[0])} → ${h(p.destination_name.split(' · ')[0])}</td><td>${statusBadge(p.status)}</td><td class="muted">${fdate(p.last_event_at||p.created_at)}</td></tr>`).join('')||'<tr><td colspan="5">Отправления не найдены</td></tr>'}</tbody></table></div><div class="table-footer"><span>Показаны ${items.length} из ${stats.total} отправлений</span><span>Нажмите на строку, чтобы открыть историю посылки.</span></div></div>`, 'parcels');
}
async function parcelNew(){const points=await api('/api/points');state.points=points.items;
 const opts=points.items.map(p=>({id:p.id,name:p.name}));
 const action=sectionTitle('Новое отправление','Заполните данные контактов, пунктов маршрута и характеристики посылки');
 return shell(`${action}<div class="two-col"><div class="panel form-panel"><form id="new-parcel-form"><h3>Отправитель</h3><div class="form-grid">${field('Имя отправителя','senderName','Мария Иванова')}${field('Телефон отправителя','senderPhone','+375 29 555-01-22')}</div>${field('Адрес отправителя','senderAddress','г. Минск, ул. Ленина, 14')}<h3>Получатель</h3><div class="form-grid">${field('Имя получателя','recipientName','Анна Новикова')}${field('Телефон получателя','recipientPhone','+375 33 222-18-40')}</div>${field('Адрес получателя','recipientAddress','г. Брест, ул. Советская, 18')}<h3>Маршрут и параметры</h3><div class="form-grid">${selectField('Пункт отправления','originPointId',opts,1)}${selectField('Пункт назначения','destinationPointId',opts,3)}${field('Вес (кг)','weight','2.4','number','',true)}${field('Характеристики','characteristics','Коробка · 20 × 15 × 8 см')}</div><div class="form-buttons"><button type="submit" class="btn btn-dark">Создать отправление</button>${btn('Отмена','parcels','light')}</div></form></div><div class="side-help"><div class="panel"><h3>После создания</h3><p>Система присвоит уникальный трек-номер и установит первый статус «Принята».</p><hr><p>Запись будет связана с:</p><ul><li>Посылкой и контактами</li><li>Пунктами маршрута</li><li>Событием приёмки</li></ul></div><div class="panel"><h3>Проверка данных</h3><p>Действие доступно оператору. В журнале событий сохранятся сотрудник, время и пункт.</p></div></div></div>`, 'parcels');
}
function timeline(history,publicView=false){return `<div class="timeline">${history.map((e,i)=>`<div class="timeline-row"><div class="timeline-marker ${i===0?'first':''} ${e.status==='Доставлена'?'done':''}"></div><div class="timeline-status"><b>${h(e.status)}</b><span>${h(e.comment)}</span></div><div class="timeline-point">${h(e.point_name)}</div><div class="timeline-time">${fdate(e.occurred_at)}</div><div class="timeline-person">${h(publicView?'':e.employee_name||'')}</div></div>`).join('')}</div>`;}
// Карточка отправления: открывается сразу после регистрации и из списка посылок.
async function parcelDetail(tracking){
 const data=await api(`/api/parcels/${encodeURIComponent(tracking)}`);
 state.parcel=data.parcel;
 const p=data.parcel,history=data.history;
 const allowed=p.status!=='Доставлена'&&(can('parcels.move')||(can('deliveries.complete')&&p.status==='Передана курьеру'));
 const actions=`${allowed?`<button class="btn btn-dark" data-action="open-event">Изменить статус</button>`:''}${can('parcels.assign')&&!p.courier_id&&['На складе','В пути'].includes(p.status)?`<button class="btn btn-light" data-action="open-assign">Назначить курьера</button>`:''}${btn('К списку',can('parcels.read')?'parcels':'deliveries','light')}`;
 const created=state.newTracking===p.tracking;
 if(created)state.newTracking='';
 return shell(`${sectionTitle('Посылка '+p.tracking,'ID '+p.id+' · создана '+ffull(p.created_at),actions)}<div class="panel parcel-summary"><div>${statusBadge(p.status)} <b>${h(p.origin_name)} → ${h(p.destination_name)}</b></div><small>Последнее событие · ${history[0]?fdate(history[0].occurred_at):'—'}</small></div><div class="info-grid"><div class="panel"><h3>Отправитель и получатель</h3><div class="form-grid"><div><b>${h(p.sender_name)}</b><p>${h(p.sender_phone)}</p></div><div><b>${h(p.recipient_name)}</b><p>${h(p.recipient_phone)}</p></div></div><p>Адрес доставки · ${h(p.recipient_address)}</p></div><div class="panel"><h3>Сведения о посылке</h3><div class="form-grid"><div><small>Вес</small><b>${h(p.weight)} кг</b></div><div><small>Характеристики</small><b>${h(p.characteristics)}</b></div></div><p>Маршрут: ${h(p.origin_name.split(' · ')[0])} → ${h(p.destination_name.split(' · ')[0])}</p>${p.courier_name?`<p>Курьер: ${h(p.courier_name)}</p>`:''}</div></div><h2>История перемещения</h2><div class="panel history-panel">${timeline(history)}</div><p class="fine parcel-tip">Изменение статуса и назначение курьера доступны через кнопки вверху карточки.</p>`,'parcels');
}
// Экран курьера с собственной навигацией и сохранением истории посылки.
async function deliveryDetail(tracking){
 const data=await api(`/api/parcels/${encodeURIComponent(tracking)}`);
 state.parcel=data.parcel;
 const p=data.parcel,history=data.history;
 const canUpdate=can('deliveries.complete')&&p.status==='Передана курьеру';
 const actions=`${canUpdate?`<button class="btn btn-dark" data-action="open-event">Изменить статус</button>`:''}${btn('К доставкам','deliveries','light')}`;
 return shell(`${sectionTitle('Карточка посылки '+p.tracking,'Изменение статуса назначенного отправления',actions)}
 <div class="panel courier-summary"><h3>История отправления</h3><div class="courier-summary-main">${statusBadge(p.status)}<b>${h(p.recipient_name)}</b><span>${h(p.destination_name)}</span></div><p class="fine">Последнее событие · ${history.length?fdate(history[0].occurred_at):'—'}</p></div>
 ${canUpdate?`<p class="fine courier-hint">Нажмите «Изменить статус», чтобы отметить вручение получателю.</p>`:''}`,'deliveries');
}
// На экране курьерских доставок каждая посылка отображается ровно один раз.
async function deliveries(){
 const [r,s]=await Promise.all([api('/api/deliveries'),api('/api/stats?scope=deliveries')]);
 const active=r.items.filter(p=>p.status!=='Доставлена');
 const isCourier=state.user?.role==='Курьер';
 return shell(`${sectionTitle('Доставки',isCourier?'Отправления, назначенные на вашу учётную запись':'Отправления, назначенные курьерам')}<div class="metric-grid">${summaryCard(isCourier?'Назначено мне':'Назначено курьерам','активные доставки',s.assigned)}${summaryCard('На маршруте','по последним событиям',s.on_route)}${summaryCard('Доставлено сегодня','сохранённых событий',s.delivered)}</div>
 <div class="delivery-list">${active.map(p=>`<article class="panel delivery-card"><div class="delivery-main"><a href="#/delivery/${h(p.tracking)}" data-go="delivery/${h(p.tracking)}" class="tracking-link">${h(p.tracking)}</a><div class="delivery-recipient"><b>${h(p.recipient_name)}</b>${statusBadge(p.status)}</div><small>${h(p.recipient_address)}</small>${!isCourier&&p.courier_name?`<small class="assigned-courier">Курьер: ${h(p.courier_name)}</small>`:''}</div><div class="delivery-route">Пункт назначения · ${h(p.destination_name)}</div><button class="btn btn-dark" type="button" data-action="delivery-status" data-tracking="${h(p.tracking)}">Обновить статус</button></article>`).join('')||'<div class="panel empty">Активных доставок нет</div>'}</div><p class="fine">После вручения выберите «Доставлена». Событие сохранит дату, сотрудника и логистический пункт. Новые отправления появятся здесь после назначения курьера.</p>`,'deliveries');
}
// Кнопка «Обновить статус» открывает карточку и диалог, как на макете.
async function openDeliveryStatus(tracking){
 state.view='delivery/'+tracking;
 location.hash='#/'+state.view;
 await render();
 if(!state.parcel||state.parcel.tracking!==tracking)throw Error('Не удалось открыть посылку');
 await eventModal();
}
function trackingScreen(){return guest(`<div class="public-body"><div class="center-heading"><h1>Где моя посылка?</h1><p>Введите номер отслеживания, чтобы увидеть текущий статус и историю перемещения.</p></div><div class="panel track-search-panel"><h3>Номер отслеживания</h3><form id="track-form"><label class="field"><span>Трек-номер</span><div class="search-flex"><input name="tracking" value="${h(state.tracking||'BY-5842-9031')}" placeholder="BY-5842-9031" required><button class="btn btn-dark" type="submit">Найти посылку</button></div></label></form><p class="fine">Например: BY-5842-9031 · Номер указан в квитанции отправителя.</p></div><div class="panel track-steps"><h3>Статусы в пути</h3><div class="steps">${['Принята','На складе','В пути','Доставлена'].map(s=>`<div class="step"><i></i><span>${s}</span></div>`).join('')}</div></div><p class="fine centered">Если номер не найден, проверьте его в квитанции или обратитесь к отправителю.</p></div>`);}
async function trackingResult(){const data=await api('/api/track/'+encodeURIComponent(state.tracking));const p=data.parcel;
 return guest(`<div class="public-body"><div class="center-heading compact"><h1>Результат отслеживания</h1></div><div class="panel track-result-summary">${statusBadge(p.status)}<h2>${h(p.tracking)}</h2><p>${h(p.origin_name)} → ${h(p.destination_name)}</p><small>Актуальное состояние: ${h(p.status)}</small></div><h2>История перемещения</h2><div class="panel history-panel">${timeline(data.history,true)}</div><div class="result-footer">${btn('Новый поиск','track','light')}<p class="fine">Публичное отслеживание показывает статус, пункты и события доставки.</p></div></div>`);
}
async function employees(){const r=await api('/api/employees');return shell(`${sectionTitle('Сотрудники','Управление учётными записями и назначенными ролями',btn('Добавить сотрудника','employee-new'))}<div class="panel employees-panel"><h3>Сотрудники</h3><p class="subtext">Активные учётные записи и назначенные роли</p><div class="table-scroll"><table class="data-table"><thead><tr><th>СОТРУДНИК</th><th>ЛОГИН</th><th>РОЛЬ</th></tr></thead><tbody>${r.items.map(v=>`<tr><td><b>${h(v.name)}</b><small class="active-text">${v.active?'Активен':'Отключён'}</small></td><td class="muted">${h(v.login)}</td><td>${h(v.role)}</td></tr>`).join('')}</tbody></table></div><p class="hint">Роль определяет доступ к приёмке, изменению статуса и управлению справочниками.</p>${btn('Роли и разрешения','roles','light')}</div>`,'employees');}
async function employeeNew(){const roles=(await api('/api/roles')).items;return shell(`${sectionTitle('Добавить сотрудника','Создайте учётную запись и назначьте роль сотруднику')}<div class="panel narrow-form"><h3>Данные сотрудника</h3><p class="subtext">Логин используется для входа в рабочую систему.</p><form id="new-employee-form">${field('Имя сотрудника','name','','text','Например, Анна Ковалёва')}${field('Логин','login','','email','name@logistica.by')}${selectField('Роль','role_id',roles)}${field('Временный пароль','password','','password','Задайте пароль для входа')}<div class="form-buttons"><button class="btn btn-dark" type="submit">Сохранить сотрудника</button>${btn('Отмена','employees','light')}</div></form></div>`,'employees');}
async function pointsScreen(){const r=await api('/api/points');return shell(`${sectionTitle('Логистические пункты','Справочник пунктов, которые используются в маршрутах и событиях',can('points.manage')?btn('Добавить пункт','point-new'):'')}<div class="panel points-panel"><h3>Логистические пункты</h3><p class="subtext">Отделения и склады, доступные для маршрутизации посылок.</p>${r.items.map(p=>`<div class="point-row"><b>${h(p.name.replace(' отделение',''))}</b><span>${h(p.kind)}</span><small>${h(p.address)}</small></div>`).join('')}</div>`,'points');}
async function pointNew(){return shell(`${sectionTitle('Добавить пункт','Укажите название, тип и адрес логистического пункта')}<div class="panel narrow-form"><h3>Данные пункта</h3><p class="subtext">Укажите адрес, который будет отображаться в истории перемещения.</p><form id="new-point-form">${field('Название пункта','name','','text','Например, Минск · Центральное')}${selectField('Тип пункта','kind',[{value:'Отделение',label:'Отделение'},{value:'Склад',label:'Склад'}])}${field('Адрес','address','','text','Улица, дом')}<div class="form-buttons"><button class="btn btn-dark" type="submit">Сохранить пункт</button>${btn('Отмена','points','light')}</div></form></div>`,'points');}
async function rolesScreen(){const r=await api('/api/roles');state.roles=r.items;state.permissions=r.permissions;
 return shell(`${sectionTitle('Роли и разрешения','Состав ролей и примеры доступных действий')}<div class="panel roles-panel"><h3>Роли системы</h3><p class="subtext">Разрешения назначаются учётной записи через выбранную роль.</p><div class="table-scroll"><table class="data-table"><thead><tr><th>РОЛЬ</th><th>ГРУППА ПРАВ</th><th>ПРИМЕР РАЗРЕШЕНИЙ</th></tr></thead><tbody>${r.items.map(role=>`<tr><td><b>${h(role.name)}</b></td><td>${h(role.name==='Администратор'?'Управление':role.name==='Курьер'?'Доставки':'Посылки')}</td><td>${h(role.permissions.slice(0,3).map(p=>permsLabels[p]||p).join(', '))}</td></tr>`).join('')}</tbody></table></div><p class="hint">Роль определяет доступ к приёмке, маршрутизации, изменению статуса и справочникам.</p>${btn('Назад к сотрудникам','employees','light')}</div>`,'employees');}
async function profile(){const u=state.user;return shell(`${sectionTitle('Профиль пользователя','Основные сведения учётной записи')}<div class="panel profile-panel"><h3>Личный профиль</h3><p class="subtext">Данные аккаунта в системе «Маршрут».</p>${[['Имя',u.name],['Логин',u.login],['Роль',u.role],['Статус',u.active?'Активен':'Отключён']].map(([k,v])=>`<div class="profile-row"><b>${h(k)}</b><span>${h(v)}</span></div>`).join('')}<div class="form-buttons">${btn('К списку отправлений',can('parcels.read')?'parcels':'deliveries','light')}</div></div>`,'');}
async function render(){
  if(!state.user && !isPublic())state.view='login';
  let html;
  try{
    if(state.view==='login')html=loginScreen();
    else if(state.view==='track')html=trackingScreen();
    else if(state.view==='track-result')html=await trackingResult();
    else if(state.view==='parcels')html=await parcelList();
    else if(state.view==='parcel-new')html=await parcelNew();
    else if(state.view.startsWith('parcel/'))html=await parcelDetail(state.view.split('/').slice(1).join('/'));
    else if(state.view.startsWith('delivery/'))html=await deliveryDetail(state.view.split('/').slice(1).join('/'));
    else if(state.view==='deliveries')html=await deliveries();
    else if(state.view==='employees')html=await employees();
    else if(state.view==='employee-new')html=await employeeNew();
    else if(state.view==='points')html=await pointsScreen();
    else if(state.view==='point-new')html=await pointNew();
    else if(state.view==='roles')html=await rolesScreen();
    else if(state.view==='profile')html=await profile();
    else html=state.user?await parcelList():loginScreen();
  }catch(error){html=guest(`<div class="panel error-page"><h2>Не удалось открыть экран</h2><p>${h(error.message)}</p>${btn('К началу',state.user?'profile':'track','light')}</div>`);}
  $('#app').innerHTML=html;
}
function modal(html){$('#overlay').innerHTML=`<div class="modal-backdrop" data-action="close-modal"><div class="modal" role="dialog" aria-modal="true" onclick="event.stopPropagation()">${html}</div></div>`;$('#overlay').querySelectorAll('button[data-action="close-modal"]').forEach(button => {
          button.addEventListener('click', event => {
            event.preventDefault();
            event.stopPropagation();
            closeModal();
          });
        });}
function closeModal(){$('#overlay').innerHTML='';}
async function eventModal(){const p=state.parcel;if(!p)return;const pts=(await api('/api/points')).items;
 const next=({'Принята':['На складе','В пути'],'На складе':['В пути','Передана курьеру'],'В пути':['На складе','Передана курьеру'],'Передана курьеру':['Доставлена'],'Доставлена':[]})[p.status]||[];
 const choices=next.filter(v=>v==='Доставлена'?can('deliveries.complete'):(can('parcels.move')&&(v!=='Передана курьеру'||p.courier_id)));
 if(state.view.startsWith('delivery/') && p.status!=='Передана курьеру'){toast('Можно подтвердить доставку только после передачи курьеру',true);return;}
 if(!choices.length){toast('Для вашей роли доступных переходов нет',true);return;}
 const options=choices.map(s=>({value:statuses.indexOf(s)+1,label:s}));
 modal(`<h2>Новое событие посылки</h2><p class="subtext">Укажите новый статус и место операции. Сотрудник и время будут записаны автоматически.</p><div class="modal-current"><span>ТЕКУЩИЙ СТАТУС</span>${statusBadge(p.status)}</div><form id="event-form">${selectField('Новый статус','status_id',options,options[0].value)}${selectField('Логистический пункт','point_id',pts.map(x=>({id:x.id,name:x.name})),(p.status==='Принята'?p.origin_id:p.destination_id))}<label class="field"><span>Комментарий к событию</span><textarea name="comment" rows="3" placeholder="Укажите детали операции">${choices[0]==='Доставлена'?'Вручена получателю.':choices[0]==='На складе'?'Посылка поступила на склад.':''}</textarea></label><p class="fine">Событие будет связано с посылкой, пунктом и учётной записью.</p><div class="form-buttons"><button type="submit" class="btn btn-dark">Записать событие</button><button type="button" class="btn btn-light" data-action="close-modal">Отмена</button></div></form>`);
}
async function assignModal(){const p=state.parcel;if(!p)return;const [couriers,points]=await Promise.all([api('/api/couriers'),api('/api/points')]);
 modal(`<h2>Назначить курьера</h2><p class="subtext">Выберите сотрудника и пункт передачи посылки.</p><form id="assign-form">${selectField('Курьер','courier_id',couriers.items.map(c=>({id:c.id,name:c.name})))}${selectField('Пункт передачи','point_id',points.items.map(c=>({id:c.id,name:c.name})),p.destination_id)}<div class="form-buttons"><button class="btn btn-dark" type="submit">Назначить</button><button class="btn btn-light" type="button" data-action="close-modal">Отмена</button></div></form>`);
}
function roleModal(id){const role=state.roles.find(r=>r.id===id);if(!role)return;
 modal(`<h2>Права роли: ${h(role.name)}</h2><p class="subtext">Изменения применяются ко всем сотрудникам с этой ролью.</p><form id="roles-form" data-role-id="${id}"><div class="permissions-list">${state.permissions.map(p=>`<label class="check"><input type="checkbox" name="permissions" value="${h(p.code)}" ${role.permissions.includes(p.code)?'checked':''}> ${h(permsLabels[p.code]||p.description)}</label>`).join('')}</div><div class="form-buttons"><button class="btn btn-dark" type="submit">Сохранить изменения</button><button class="btn btn-light" type="button" data-action="close-modal">Отмена</button></div></form>`);
}
document.addEventListener('click',async event=>{
 const element=event.target.closest('[data-go],[data-action],[data-filter],[data-roleedit]');if(!element)return;
 if(element.dataset.go){event.preventDefault();go(element.dataset.go);return;}
 if(element.dataset.filter){state.filter=element.dataset.filter;render();return;}
 
 const action=element.dataset.action;
 if(action==='close-modal'){closeModal();return;}
 if(action==='open-event'){try{await eventModal();}catch(e){toast(e.message,true);}return;}
 if(action==='delivery-status'){try{await openDeliveryStatus(element.dataset.tracking);}catch(e){toast(e.message,true);}return;}
 if(action==='open-assign'){try{await assignModal();}catch(e){toast(e.message,true);}return;}
 if(action==='logout'){event.preventDefault();try{await api('/api/logout',{method:'POST'});state.user=null;closeModal();$('#toasts').replaceChildren();go('login');}catch(e){toast(e.message,true);}}
});
document.addEventListener('submit',async event=>{
 const form=event.target;event.preventDefault();const data=getForm(form);const id=form.id;
 try{
   if(id==='login-form'){const r=await api('/api/login',{method:'POST',body:data});state.user=r.user;go(can('parcels.read')?'parcels':can('deliveries.read')?'deliveries':'profile');}
   if(id==='track-form'){state.tracking=data.tracking.trim().toUpperCase();go('track-result');}
   if(id==='new-parcel-form'){const r=await api('/api/parcels',{method:'POST',body:data});state.newTracking=r.tracking;toast('Отправление создано: '+r.tracking);go('parcel/'+r.tracking);}
   if(id==='new-employee-form'){await api('/api/employees',{method:'POST',body:data});toast('Сотрудник добавлен');go('employees');}
   if(id==='new-point-form'){await api('/api/points',{method:'POST',body:data});toast('Логистический пункт добавлен');go('points');}
   if(id==='event-form'){await api('/api/parcels/'+encodeURIComponent(state.parcel.tracking)+'/events',{method:'POST',body:data});closeModal();toast('Событие записано');if(state.view.startsWith('delivery/'))go('deliveries');else render();}
   if(id==='assign-form'){await api('/api/parcels/'+encodeURIComponent(state.parcel.tracking)+'/assign',{method:'POST',body:data});closeModal();toast('Курьер назначен');render();}
   if(id==='roles-form'){await api('/api/roles/'+form.dataset.roleId+'/permissions',{method:'PUT',body:{permissions:Array.from(form.querySelectorAll('input:checked')).map(x=>x.value)}});closeModal();toast('Права роли обновлены');const session=await api('/api/session');state.user=session.user;render();}
 }catch(e){toast(e.message,true);}
});
document.addEventListener('keydown',event=>{
 if(event.key==='Escape')closeModal();
 if(event.key==='Enter'&&event.target.id==='parcel-search'){event.preventDefault();state.search=event.target.value.trim();render();}
});
window.addEventListener('hashchange',()=>{
 const hash=location.hash.replace(/^#\//,'');
 if(hash&&hash!==state.view){state.view=hash;render();}
});
(async()=>{try{state.user=(await api('/api/session')).user;}catch(e){toast(e.message,true);}
 const fromHash=location.hash.replace(/^#\//,'');state.view=fromHash||(state.user?(can('parcels.read')?'parcels':'deliveries'):'login');render();})();
