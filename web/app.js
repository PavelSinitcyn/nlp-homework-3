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
 $('page').innerHTML=(cmp?'<h1>Сравнение методов поиска</h1><p class="sub">Сравните ответы на один вопрос и откройте найденные страницы.</p>':
 '<div class="hero"><div><div class="over">База знаний · PostgreSQL 17.12</div><h1>Спросите о PostgreSQL</h1><p>Настройка сервера, индексы и оптимизация запросов. Каждый ответ можно сверить с руководством.</p></div><img src="/atlas.svg" alt=""></div>')+
 '<form class="prompt"><textarea id="q" rows="3" maxlength="450" minlength="2" required aria-label="Вопрос" placeholder="Например, для чего нужен autovacuum?"></textarea><div class="foot">'+
 (cmp?'<div class="pill">Все методы</div>':'<div class="field"><small>Метод поиска</small><select id="mode" aria-label="Метод поиска" onchange="mode=this.value">'+opts(info.modes,mode)+'</select></div>')+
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
 try{const res=await api('explain',{q:lastQ,mode:lastRows[i].mode});target.innerHTML='<b>Черновик Qwen2.5 '+(info.pro?'1.5B':'0.5B')+'</b><p>'+esc(res.text)+'</p><small>Сверьте с PDF. Пересказ может содержать ошибки.</small>'}
 catch(e){target.textContent=e.message}finally{btn.disabled=false}
}
function book(){
 $('page').innerHTML='<h1>База знаний</h1><p class="sub">Русская документация PostgreSQL 17.12 · 3 040 страниц</p><article class="box"><h2>Что входит в поиск</h2><p>В индексе '+info.pages+' страниц и '+info.chunks+' фрагментов. Номера относятся к страницам PDF, а не к печатной нумерации.</p><div class="columns">'+[[448,'Индексы и производительность'],[551,'Администрирование сервера'],[1538,'Команды и утилиты'],[2266,'Системные каталоги']].map(([n,t])=>pdf(n,t)).join('')+'</div></article><article class="box"><h2>Как читать ответы</h2><p>Основной ответ собирается из найденных фрагментов. Для ряда параметров извлекается значение по умолчанию. Если подтверждения нет, уточните запрос. Значения вашей работающей базы могут отличаться.</p><p>Кнопка «Объяснить с Qwen» запускает локальную генерацию. Приложение не подключается к серверу БД и не выполняет SQL.</p></article>'
}
function matrix(title,table,note){
 if(!table)return '';
 const keys=Object.keys(report.labels);
 return '<section class="box"><h2>'+esc(title)+'</h2><small>'+esc(note)+'</small><div class="table"><table><thead><tr><th>Система</th><th>Факты</th><th>Раздел</th><th>Предпосылки</th><th>Утилиты</th><th>Пары</th><th>Итого</th></tr></thead><tbody>'+
 Object.entries(table).map(([k,r])=>'<tr><td>'+esc(report.systems[k])+'</td>'+keys.map(t=>'<td>'+r.acc[t]+'</td>').join('')+'<td>'+r.total+'/60 · '+(100*r.total/60).toFixed(1)+'%</td></tr>').join('')+'</tbody></table></div></section>'
}
function diagnostics(){
 return '<section class="box"><h2>Поиск и ложные утверждения</h2><small>Hit и Both показывают, сколько раз нужный раздел или оба параметра вошли в первые пять результатов. MRR — средний обратный ранг раздела. Последняя колонка показывает ошибки на шести вымышленных именах.</small><div class="table"><table><thead><tr><th>Система</th><th>Hit@5</th><th>MRR@5</th><th>Both@5</th><th>Ошибки</th></tr></thead><tbody>'+
 Object.entries(report.table).map(([k,r])=>'<tr><td>'+esc(report.systems[k])+'</td><td>'+(r.hit==null?'—':r.hit+'/12')+'</td><td>'+(r.mrr==null?'—':r.mrr.toFixed(3))+'</td><td>'+(r.both==null?'—':r.both+'/12')+'</td><td>'+r.false+'/6</td></tr>').join('')+'</tbody></table></div></section>'
}
function atlasPanel(){
 if(!report.pro)return '';
 const {splits,records}=report.pro;
 const row=(name,r,n)=>'<tr><td>'+esc(name)+'</td>'+Object.keys(report.labels).map(k=>'<td>'+r.acc[k]+'</td>').join('')+'<td>'+r.total+'/'+n+' · '+(100*r.total/n).toFixed(1)+'%</td></tr>';
 const table='<div class="table"><table><thead><tr><th>Выборка</th><th>Факты</th><th>Раздел</th><th>Предпосылки</th><th>Утилиты</th><th>Пары</th><th>Всего</th></tr></thead><tbody>';
 const extended=report.extended?'<section class="box"><h2>Проверка на новых объектах</h2><small>Первые две модели выбирают букву без справки. Пять исходных ассистентов оцениваются по тексту и страницам. Atlas выбирает текст варианта. Разные правила оценки учитывайте отдельно.</small>'+table+
 Object.entries(report.extended).map(([m,v])=>row(report.systems[m],v.holdout,20)).join('')+row('Atlas · 1.5B',splits.holdout,20)+'</tbody></table></div></section>':'';
 return '<section class="box"><h2>Atlas · Qwen2.5 1.5B</h2><small>MiniLM и Cross-Encoder · выбор текста из четырёх вариантов без бонуса к логитам. В новой выборке другие объекты документации.</small>'+table+
 (report.control?row('Без поиска · исходные',report.control.splits.test,60):'')+row('Atlas · исходные',splits.test,60)+(report.control?row('Без поиска · новые',report.control.splits.holdout,20):'')+row('Atlas · новые',splits.holdout,20)+'</tbody></table></div>'+
 '<div class="filters"><select id="atlasSplit" aria-label="Выборка" onchange="atlasRows()"><option value="test">Исходные · 60</option><option value="holdout">Новые · 20</option></select><select id="atlasTask" aria-label="Задача Atlas" onchange="atlasRows()">'+opts(report.labels,'facts')+'</select></div><div id="atlasRows"></div></section>'+extended
}
function atlasRows(){
 if(!$('atlasRows'))return;
 $('atlasRows').innerHTML=report.pro.records.filter(r=>r.split===$('atlasSplit').value&&r.id.startsWith($('atlasTask').value+'-')).map(r=>{
 const x=r.result,control=report.control?.records.find(z=>z.id===r.id);
 return '<details><summary class="'+(r.correct?'good':'error')+'">'+(r.correct?'✓ ':'✕ ')+esc(r.question)+'</summary><p>Ответ Qwen 1.5B: <b>'+esc(x.prediction)+'</b>'+(control?'<br>Без справки: '+esc(control.result.prediction):'')+'<br>Эталон: <b>'+esc(r.answer)+'</b></p><p>Варианты: '+r.options.map(esc).join(' · ')+'</p><p>Справка: '+esc(x.context)+'</p>'+x.used.map(d=>pdf(d.page,d.key+' · '+d.page)).join(' ')+(info.pro?'<div class="filters"><button class="outline" data-id="'+esc(r.id)+'" data-mode="atlas" onclick="replay(this)">Запустить Atlas заново</button><p aria-live="polite"></p><button class="outline" data-id="'+esc(r.id)+'" data-mode="control" onclick="replay(this)">Без поиска</button><p aria-live="polite"></p></div>':'')+'</details>'
 }).join('')
}
async function metrics(){
 $('page').innerHTML='<h1>Бенчмарк</h1><p class="sub">60 вопросов · 5 наборов по 12 заданий · 7 систем</p><div id="scores">Загружаю результаты…</div>';
 try{report=await api('benchmark');if(view!=='eval')return;
 $('scores').innerHTML=atlasPanel()+matrix('Исходный эксперимент с бонусом',report.table,'Первые две модели отвечают без документов. В остальных версиях SmolLM2 получает справку и +6 к логиту буквы при точном совпадении варианта с извлечённым ответом.')+
 matrix('Qwen со справкой без бонуса',report.extra?.qwen_rag,'Те же вопросы и варианты. Для сравнения используйте строку Qwen2.5 без документов в первой таблице.')+
 matrix('SmolLM2 со справкой без бонуса',report.extra?.neutral,'После отключения поправки SmolLM2 всегда выбирала A. В этом тесте извлечение и правило выбора определили прирост баллов первой таблицы.')+
 matrix('Ответы приложения с источниками',report.extra?.answers,'Вопросы отправили без вариантов. Проверили текст по правилам и ссылки на нужные страницы. Для вымышленного имени ожидали отказ. Дополнительный пересказ Qwen в эту проверку не входит.')+
 diagnostics()+
 '<article class="box"><h2>Проверить отдельные ответы</h2><div class="filters"><select id="sys" aria-label="Система" onchange="inspectRows()">'+opts(report.systems,'graph')+'</select><select id="task" aria-label="Датасет" onchange="inspectRows()">'+opts(report.labels,'facts')+'</select></div><div id="rows"></div></article>';atlasRows();inspectRows()
 }catch(e){if($('scores'))$('scores').textContent=e.message}
}
function inspectRows(){
 const sys=$('sys').value,task=$('task').value;
 const mark=ok=>ok?'✓ ':'✕ ';
 $('rows').innerHTML=report.details.filter(r=>r.system===sys&&r.id.startsWith(task+'-')).map(r=>'<details><summary class="'+(r.correct?'good':'error')+'">'+mark(r.correct)+esc(r.question)+'</summary><p>Эталон: <b>'+esc(r.answer)+'</b><br>Выбор системы: '+esc(r.result.prediction)+(r.neutral?'<br>Без бонуса · SmolLM2: '+mark(r.neutral.passed)+esc(r.neutral.prediction):'')+'</p>'+
 (r.qwen_rag?'<p>Qwen со справкой: '+mark(r.qwen_rag.passed)+esc(r.qwen_rag.prediction)+'</p>':'')+
 '<p>'+r.options.map((x,i)=>'ABCD'[i]+') '+esc(x)).join(' · ')+'</p>'+
 (info.model&&sys!=='smol'?'<button type="button" class="outline" data-id="'+esc(r.id)+'" data-mode="'+esc(sys)+'" onclick="replay(this)">Запустить Qwen заново</button><p aria-live="polite"></p>':'')+
 (r.result.context?'<p>Контекст модели: '+esc(r.result.context)+'</p>':'')+
 (r.answers?'<b>'+mark(r.answers.passed)+'Ответ приложения</b><div class="answer">'+esc(r.answers.answer)+'</div>'+r.answers.used.map(x=>pdf(x.page,x.key+' · '+x.page)).join(' '):'')+
 (r.sources.length?'<p>Эталонные источники · '+r.sources.map(x=>pdf(x.page,x.key+' · '+x.page)).join(' ')+'</p>':'')+'</details>').join('')
}
async function replay(btn){
 const out=btn.nextElementSibling;
 btn.disabled=true;out.textContent='Qwen выполняет задание без бонуса. Дождитесь ответа…';
 try{
 const r=await api('replay',{id:btn.dataset.id,mode:btn.dataset.mode});
 out.textContent=(r.correct?'✓ ':'✕ ')+'Новый ответ Qwen: '+r.prediction+(r.context?' · Справка: '+r.context:' · Без документов');
 }catch(e){out.textContent=e.message}finally{btn.disabled=false}
}
window.onhashchange=route;
api('info').then(x=>{info=x;if(x.pro)mode='atlas';$('status').textContent=x.pages.toLocaleString('ru')+' страниц в индексе';route()}).catch(e=>$('page').textContent=e.message);
