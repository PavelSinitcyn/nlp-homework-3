const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[<>&"']/g,k=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[k]));
const paths={ask:'M4 4h16v13H9l-5 4z M8 9h8 M8 13h5',compare:'M3 4h7v16H3z M14 4h7v16h-7z',eval:'M3 4v16h18 M8 15v-4 M13 15V5 M18 15V8',book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',arrow:'M4 12h16M14 6l6 6-6 6',go:'M6 18 18 6M6 6h12v12',data:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',gear:'M3 7h8m4 0h6M3 17h4m4 0h10M13 5a2 2 0 1 0 .01 0M9 15a2 2 0 1 0 .01 0',layers:'m2 7 10-5 10 5-10 5z M2 12l10 5 10-5M2 17l10 5 10-5',tool:'m4 6 6 6-6 6M13 18h7'};
const icon=k=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>';
const nav={ask:'Ассистент',compare:'Сравнение',eval:'Бенчмарк',book:'База знаний'};
const examples=[['gear','Каково значение work_mem по умолчанию?'],['data','Какую утилиту использовать, чтобы выгрузить одну базу в архив?'],['layers','Каковы значения по умолчанию для seq_page_cost и random_page_cost?'],['tool','Что регулирует параметр vacuum_turbo_mode?']];
let info,report,view='ask',mode='graph',historyQ=JSON.parse(localStorage.getItem('pg-atlas')||'[]'),requestId=0;
const opts=(obj,active)=>Object.entries(obj).map(([v,t])=>'<option value="'+v+'" '+(active===v?'selected':'')+'>'+esc(t)+'</option>').join('');
const pdf=(n,label)=>'<a target="_blank" rel="noopener" href="/manual.pdf#page='+n+'">'+esc(label||('PDF · стр. '+n))+' ↗</a>';
async function api(path,body){
 const res=await fetch('/api/'+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
 if(!res.ok){const d=await res.json().catch(()=>({}));throw Error(typeof d.detail==='string'?d.detail:'Не удалось получить ответ сервера')}
 return res.json()
}
function recent(){
 $('recent').innerHTML=historyQ.map((q,i)=>'<button title="'+esc(q)+'" onclick="repeatQ('+i+')">'+esc(q)+'</button>').join('')||'<small style="display:block;color:#9eb3bd;padding:0 12px">Здесь появится история этого браузера.</small>'
}
function repeatQ(i){const q=historyQ[i];if(!['ask','compare'].includes(view)){history.replaceState(null,'','#ask');route()}ask(q)}
function route(){
 if(!info)return;
 ++requestId;view=location.hash.slice(1);if(!nav[view])view='ask';
 $('nav').innerHTML=Object.entries(nav).map(([k,t])=>'<a class="'+(k===view?'active':'')+'" href="#'+k+'">'+icon(k)+t+'</a>').join('');
 $('crumb').textContent=nav[view];recent();window.scrollTo(0,0);
 if(view==='eval'){metrics();return}
 if(view==='book'){book();return}
 const cmp=view==='compare';
 $('page').innerHTML=(cmp?'<h1>Пять методов поиска</h1><p class="sub">Сравните ответы на один вопрос и откройте найденные страницы.</p>':
 '<div class="hero"><div><div class="over">База знаний · PostgreSQL 17.12</div><h1>Спросите о PostgreSQL</h1><p>Настройка сервера, индексы и оптимизация запросов. Каждый ответ можно сверить с руководством.</p></div><img src="/atlas.svg" alt=""></div>')+
 '<form class="prompt"><textarea id="q" rows="3" maxlength="450" minlength="2" required aria-label="Вопрос" placeholder="Например, для чего нужен autovacuum?"></textarea><div class="foot">'+
 (cmp?'<div class="pill">Все 5 версий</div>':'<div class="field"><small>Метод поиска</small><select id="mode" aria-label="Метод поиска" onchange="mode=this.value">'+opts(info.modes,mode)+'</select></div>')+
 '<button id="submit" class="primary">'+(cmp?'Сравнить':'Спросить')+icon('arrow')+'</button></div></form><section id="answer"></section>'+
 '<div class="row"><h2>Примеры вопросов</h2></div><div class="tiles">'+examples.map(([k,t],i)=>'<button class="tile" onclick="ask(examples['+i+'][1])"><span class="glyph">'+icon(k)+'</span>'+esc(t)+icon('go')+'</button>').join('')+'</div>';
 $('q').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();ask($('q').value)}};
 document.querySelector('form').onsubmit=e=>{e.preventDefault();ask($('q').value)};
}
function output(r,i){
 const refs=r.sources.map(d=>'<details><summary>'+(d.used?'Источник':'Также найдено')+' · '+esc(d.title)+' · стр. '+d.page+(d.end>d.page?'–'+d.end:'')+'</summary><p>'+esc(d.text)+'</p>'+pdf(d.page)+'</details>').join('');
 return '<article class="box"><div class="row"><span class="pill">'+esc(info.modes[r.mode])+'</span><small>Поиск · '+r.ms+' мс</small></div><div class="answer">'+esc(r.answer)+'</div><div class="filters">'+r.sources.filter(d=>d.used).map(d=>pdf(d.page)).join(' ')+
 (info.model&&!r.refused?'<button class="outline" onclick="explain(this,'+i+')">Объяснить с Qwen</button>':'')+'</div><div id="more'+i+'" class="extra"></div>'+refs+'</article>'
}
let lastQ='',lastRows=[];
async function ask(text){
 const q=text.trim();if(q.length<2)return;
 const seq=++requestId;$('q').value=q;$('submit').disabled=true;$('answer').innerHTML='<p class="wait">Ищу по руководству…</p>';
 try{
 const rows=await api('ask',{q,mode:view==='compare'?'all':mode});if(seq!==requestId)return;
 lastRows=rows;lastQ=q;historyQ=[q,...historyQ.filter(x=>x!==q)].slice(0,7);localStorage.setItem('pg-atlas',JSON.stringify(historyQ));recent();
 $('answer').innerHTML='<div class="row"><h2>'+(view==='compare'?'Ответы систем':'Ответ по источникам')+'</h2><button class="link" onclick="route()">Новый вопрос</button></div>'+rows.map(output).join('')+'<div style="height:34px"></div>';
 $('answer').scrollIntoView({behavior:'smooth',block:'start'})
 }catch(e){if(seq===requestId)$('answer').innerHTML='<p class="error">'+esc(e.message)+'</p>'}
 finally{if(seq===requestId)$('submit').disabled=false}
}
async function explain(btn,i){
 const target=$('more'+i);btn.disabled=true;target.textContent='Локальная модель готовит пересказ. На CPU это может занять несколько минут…';
 try{const res=await api('explain',{q:lastQ,mode:lastRows[i].mode});target.innerHTML='<b>Черновик Qwen2.5</b><p>'+esc(res.text)+'</p><small>Сверьте с PDF. Пересказ может содержать ошибки.</small>'}
 catch(e){target.textContent=e.message}finally{btn.disabled=false}
}
function book(){
 $('page').innerHTML='<h1>База знаний</h1><p class="sub">Русская документация PostgreSQL 17.12 · 3 040 страниц</p><article class="box"><h2>Что входит в поиск</h2><p>В индексе '+info.pages+' страниц и '+info.chunks+' фрагментов. Номера относятся к страницам PDF, а не к печатной нумерации.</p><div class="columns">'+[[448,'Индексы и производительность'],[551,'Администрирование сервера'],[1538,'Команды и утилиты'],[2266,'Системные каталоги']].map(([n,t])=>pdf(n,t)).join('')+'</div></article><article class="box"><h2>Как читать ответы</h2><p>Основной ответ собирается из найденных фрагментов. Для ряда параметров извлекается значение по умолчанию. Если подтверждения нет, уточните запрос. Значения вашей работающей базы могут отличаться.</p><p>Кнопка «Объяснить с Qwen» запускает локальную генерацию. Приложение не подключается к серверу БД и не выполняет SQL.</p></article>'
}
async function metrics(){
 $('page').innerHTML='<h1>Бенчмарк</h1><p class="sub">60 тестовых вопросов · 7 систем · 4 варианта ответа</p><div id="scores">Загружаю результаты…</div>';
 try{report=await api('benchmark');if(view!=='eval')return;
 const keys=Object.keys(report.labels);
 $('scores').innerHTML='<section class="box"><h2>Правильные ответы</h2><small>По 12 заданий в каждом наборе. Последняя колонка — доля верных ответов из 60.</small><div class="table"><table><thead><tr><th>Система</th><th>Факты</th><th>Раздел</th><th>Отказы</th><th>Утилиты</th><th>Пары</th><th>Итого</th></tr></thead><tbody>'+
 Object.entries(report.table).map(([k,r])=>'<tr><td>'+esc(report.systems[k])+'</td>'+keys.map(t=>'<td>'+r.acc[t]+'</td>').join('')+'<td>'+(100*r.total/60).toFixed(1)+'%</td></tr>').join('')+'</tbody></table></div><p class="tip">Первые две модели отвечали без документов. В остальных версиях SmolLM2 получает сжатую справку и бонус к оценке варианта при точном извлечении. Эти баллы не оценивают свободный пересказ Qwen.</p></section>'+
 '<article class="box"><h2>Проверить отдельные ответы</h2><div class="filters"><select id="sys" aria-label="Система" onchange="inspectRows()">'+opts(report.systems,'graph')+'</select><select id="task" aria-label="Датасет" onchange="inspectRows()">'+opts(report.labels,'facts')+'</select></div><div id="rows"></div></article>';inspectRows()
 }catch(e){if($('scores'))$('scores').textContent=e.message}
}
function inspectRows(){
 const sys=$('sys').value,task=$('task').value;
 $('rows').innerHTML=report.details.filter(r=>r.system===sys&&r.id.startsWith(task+'-')).map(r=>'<details><summary class="'+(r.correct?'good':'error')+'">'+(r.correct?'✓ ':'✕ ')+esc(r.question)+'</summary><p>Ответ системы: <b>'+esc(r.result.prediction)+'</b><br>Эталон: <b>'+esc(r.answer)+'</b></p>'+(r.result.context?'<p>Контекст модели: '+esc(r.result.context)+'</p>':'')+r.sources.map(x=>pdf(x.page,x.key+' · '+x.page)).join(' ')+'</details>').join('')
}
window.onhashchange=route;
api('info').then(x=>{info=x;$('status').textContent=x.pages.toLocaleString('ru')+' страниц в индексе';route()}).catch(e=>$('page').textContent=e.message);
