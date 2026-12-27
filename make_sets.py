"""Проверяемый банк вопросов. Последние четыре строки каждой группы служат для настройки."""
import json
import random
from pathlib import Path
from itertools import combinations

DIR=Path(__file__).parent/'datasets'
rng=random.Random(1712)
names=['facts','search','refusal','tools','pairs']


def save(name,rows):
    data=[]
    for i,(q,correct,choices,refs) in enumerate(rows):
        opts=list(dict.fromkeys([correct]+choices))
        assert len(opts)==4,opts
        rng.shuffle(opts)
        data.append(dict(id=f'{name}-{i+1:02}',split='test' if i<12 else 'dev',question=q,
                         options=opts,answer=correct,refs=refs))
    assert len(data)==16
    (DIR/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')


facts=[
('work_mem','4MB','1MB 8MB 64MB'),
('max_connections','100','50 200 500'),
('port','5432','5433 3306 6432'),
('autovacuum_max_workers','3','2 4 8'),
('checkpoint_timeout','5min','1min 10min 15min'),
('random_page_cost','4.0','1.0 2.0 8.0'),
('default_statistics_target','100','10 50 1000'),
('maintenance_work_mem','64MB','4MB 8MB 128MB'),
('max_worker_processes','8','2 4 16'),
('wal_level','replica','logical minimal archive'),
('log_min_duration_statement','-1','0 100 1000'),
('autovacuum_vacuum_scale_factor','0.2','0.01 0.05 0.1'),
('max_parallel_workers_per_gather','2','0 4 8'),
('seq_page_cost','1.0','0.1 2.0 4.0'),
('max_wal_senders','10','5 20 100'),
('autovacuum_naptime','1min','5min 10min 30min')]
save('facts',[(f'Каково типичное значение {p} по умолчанию в PostgreSQL 17?',a,opts.split(),[p]) for p,a,opts in facts])
search=[
('индексы по выражениям','11.7','11.3 11.6 11.8'),
('частичные индексы с предикатом','11.8','11.2 11.5 11.9'),
('использование EXPLAIN для просмотра плана','14.1','14.2 14.4 15.3'),
('статистику для планировщика','14.2','14.1 14.3 15.2'),
('настройки потребления ресурсов','19.4','19.3 19.5 19.7'),
('автоматическую очистку таблиц в конфигурации сервера','19.10','19.6 19.8 19.11'),
('правила файла pg_hba.conf','20.1','19.1 20.2 21.1'),
('восстановление на момент времени PITR','25.3','25.1 25.2 26.4'),
('горячий резерв Hot Standby','26.4','26.2 26.3 27.1'),
('просмотр информации о блокировках','27.3','27.1 27.2 27.4'),
('фильтры строк при логической репликации','29.4','29.2 29.5 29.7'),
('условия применения JIT','30.2','30.1 30.3 30.4'),
('составные индексы','11.3','11.2 11.4 11.9'),
('параллельные планы','15.3','15.1 15.2 15.4'),
('регулярную переиндексацию','24.2','24.1 24.3 25.2'),
('асинхронное подтверждение транзакций','28.4','28.1 28.5 28.6')]
save('search',[(f'В каком разделе второго уровня руководства PostgreSQL 17 описаны {q}?',a,o.split(),[a]) for q,a,o in search])
refusal=[
('wal_compression','сжатие образов страниц WAL'),
('auto_index_builder',None),
('shared_pool_size',None),
('log_lock_waits','журналирование долгих ожиданий блокировок'),
('checkpoint_boost',None),
('enable_hashjoin','планы с хеш-соединением'),
('vacuum_turbo_mode',None),
('enable_seqscan','планы с последовательным сканированием'),
('track_io_timing','измерение времени операций ввода-вывода'),
('max_query_ram',None),
('archive_mode','архивирование WAL'),
('replica_auto_repair',None),
('query_cache_size',None),
('jit','JIT-компиляция'),
('log_connections','журналирование подключений'),
('smart_wal_flush',None)]
no='Нет такого параметра'
pool=[a for _,a in refusal if a]
rows=[]
for p,a in refusal:
    opts=rng.sample([x for x in pool if x!=a],2) if a else rng.sample(pool,3)
    if a:opts.append(no)
    rows.append((f'Что регулирует штатный параметр {p} в PostgreSQL 17?',a or no,opts,[p] if a else []))
save('refusal',rows)
tools=[
('выгрузить одну базу в архив формата custom','pg_dump'),
('выгрузить все базы, роли и табличные пространства в SQL','pg_dumpall'),
('восстановить базу из архива pg_dump формата custom','pg_restore'),
('проверить готовность сервера принимать соединения','pg_isready'),
('создать базовую резервную копию работающего кластера','pg_basebackup'),
('проверить резервную копию по манифесту','pg_verifybackup'),
('выполнить нагрузочное тестирование транзакций','pgbench'),
('синхронизировать разошедшиеся копии кластера после смены ведущего узла','pg_rewind'),
('инициализировать новый кластер баз данных','initdb'),
('проверить, включить или отключить контрольные суммы данных в кластере','pg_checksums'),
('переиндексировать базы из командной строки','reindexdb'),
('объединить цепочку инкрементальных копий в полную','pg_combinebackup'),
('перенести кластер на новую основную версию PostgreSQL','pg_upgrade'),
('вывести содержимое управляющего файла кластера','pg_controldata'),
('прочитать WAL в понятном человеку виде','pg_waldump'),
('очистить и проанализировать базы из командной строки','vacuumdb')]
save('tools',[(f'Какая утилита PostgreSQL позволяет {q}?',a,rng.sample([x for _,x in tools if x!=a],3),[a]) for q,a in tools])
pairs=[
('work_mem','maintenance_work_mem','4MB','64MB','8MB'),
('max_connections','max_worker_processes','100','8','10'),
('autovacuum_max_workers','max_wal_senders','3','10','8'),
('seq_page_cost','random_page_cost','1.0','4.0','2.0'),
('max_parallel_workers_per_gather','max_worker_processes','2','8','4'),
('autovacuum_naptime','checkpoint_timeout','1min','5min','10min'),
('max_wal_senders','max_connections','10','100','50'),
('default_statistics_target','autovacuum_max_workers','100','3','10'),
('max_worker_processes','max_wal_senders','8','10','4'),
('max_parallel_workers_per_gather','autovacuum_max_workers','2','3','4'),
('max_connections','max_parallel_workers_per_gather','100','2','4'),
('default_statistics_target','max_worker_processes','100','8','4'),
('autovacuum_max_workers','max_connections','3','100','50'),
('max_wal_senders','max_parallel_workers_per_gather','10','2','4'),
('max_worker_processes','autovacuum_max_workers','8','3','4'),
('max_wal_senders','default_statistics_target','10','100','50')]
save('pairs',[(f'Каковы типичные значения по умолчанию для {p} и {q} соответственно?',a+' / '+b,
                [b+' / '+a,a+' / '+c,c+' / '+b],[p,q]) for p,q,a,b,c in pairs])
