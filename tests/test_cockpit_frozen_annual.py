import json
import threading
from copy import deepcopy

from fastapi import FastAPI
from fastapi.testclient import TestClient

import pytest

from bi_agent.cockpit.frozen import FrozenAnnualStore, FrozenAnnualService, FrozenCockpitSurface, STAGES


@pytest.fixture(autouse=True)
def _business_year_2026(monkeypatch):
    # The fixtures below are 2026 releases; the configured year must match.
    monkeypatch.setenv('COCKPIT_BUSINESS_YEAR', '2026')


def fixture(tmp_path):
    body={'period':'2026','createdAt':1,'basis':'test annual evidence','items':{}}
    for stage in STAGES:
        body['items'][stage]={'id':stage,'status':'limited','updatedAt':1,
            'context':{'stage':stage,'period':'2026','id':1},
            'result':{'cardContract':'cockpit-cards-v1','summary':'年度分析结果',
                      'causes':[],'recommendations':[],'limitations':['测试证据范围有限']},
            'evidence':{'facts':[],'records':[]}}
    seed=tmp_path/'seed.json';seed.write_text(json.dumps(body))
    return FrozenAnnualStore(tmp_path/'release.db',seed),seed,body


def test_first_open_all_roles_and_scopes_never_recompute(tmp_path):
    store,_,_=fixture(tmp_path);calls=[]
    service=FrozenAnnualService(store,lambda period:calls.append(period))
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    version=store.read()['version']
    for role in (1,2):
        for scope in ('default','month-filter'):
            data=client.get('/api/cockpit/ai-publications',params={'id':role,'uiScope':scope}).json()
            assert (data['readyCount'],data['missingCount'],data['updatingCount'])==(15,0,0)
            assert data['version']==version
            assert data['appliesToPageFilters'] is False
    for endpoint in ('analyses','analyses/refresh','publications/refresh','stages/order/preheat'):
        assert client.post('/api/cockpit/'+endpoint,json={'stage':'order'}).status_code==200
    assert calls==[]


def test_atomic_manual_refresh_dedup_and_failure_retains_published(tmp_path):
    store,seed,body=fixture(tmp_path);started=threading.Event();finish=threading.Event();done=threading.Event()
    old=store.read()['version'];calls=[]
    def recompute(period):
        calls.append(period);started.set();finish.wait(5)
        candidate=deepcopy(body);candidate['createdAt']=2
        return candidate
    original_finish=store.finish
    def mark(*args):original_finish(*args);done.set()
    store.finish=mark
    service=FrozenAnnualService(store,recompute)
    assert service.refresh()['queued'];assert started.wait(2)
    assert not service.refresh()['queued'];assert store.read()['version']==old
    finish.set();assert done.wait(2)
    assert calls==['2026'];assert store.read()['version']!=old
    new=store.read()['version']
    # A restart imports no older seed over a successful manual publication.
    assert FrozenAnnualStore(store.path,seed).read()['version']==new
    done.clear();service.recompute=lambda p: {'period':p,'items':{}}
    service.refresh();assert done.wait(2)
    assert store.job()['status']=='failed';assert store.read()['version']==new


def test_startup_and_html_same_release_with_compression(tmp_path):
    from starlette.middleware.gzip import GZipMiddleware
    from starlette.responses import HTMLResponse
    store,_,_=fixture(tmp_path);app=FastAPI();app.add_middleware(GZipMiddleware,minimum_size=1)
    @app.get('/cockpit/analysis')
    def page():return HTMLResponse('<html><head></head><body>test</body></html>')
    @app.get('/api/cockpit/startup')
    def startup():return {'cards':{},'cardsByPage':{}}
    client=TestClient(FrozenCockpitSurface(app,FrozenAnnualService(store)))
    assert 'COCKPIT_FIXED_ANNUAL=true' in client.get('/cockpit/analysis').text
    data=client.get('/api/cockpit/startup?page=analysis').json()
    assert data['cards'] and data['cardsVersion']==store.read()['version']


def test_risk_shortlist_limits_display_without_rewriting_analysis(tmp_path, monkeypatch):
    store,_,_=fixture(tmp_path);version=store.read()['version']
    monkeypatch.setattr('bi_agent.cockpit.frozen.summarize_risk_counts', lambda slots: {
        domain: {'count':10,'findings':[{'id':str(i),'title':'风险'+str(i)} for i in range(10)]}
        for domain in ('sales','shipment')})
    result=FrozenAnnualService(store).envelope(1)
    for domain in ('sales','shipment'):
        assert result['riskCounts'][domain]['count']==3
        assert result['riskCounts'][domain]['totalCount']==10
        assert len(result['riskCounts'][domain]['findings'])==3
    assert store.read()['version']==version


def test_manual_refresh_uses_public_query_data_envelope(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from bi_agent.cockpit.frozen import recompute_from_router
    app=FastAPI()
    expected={"rows":[{"value":17}]}
    @app.post('/api/cockpit/data/query')
    def query():
        return dict(data=expected,receiptId='query-receipt',receivedAt=1,expiresAt=100)
    captured={}
    class Manager:
        def __init__(self,store,config,query,start,**kwargs):
            captured['query']=query
    monkeypatch.setattr('bi_agent.cockpit.refresh.RefreshManager',Manager)
    monkeypatch.setattr('bi_agent.cockpit.ap_gateway.get_gateway',lambda:SimpleNamespace(config=object()))
    recompute_from_router(app,tmp_path)
    assert captured['query'](1,'analysis',{'analysisConfig':{}})==expected


def test_card_refresh_runs_only_its_own_stage_and_later_cards_queue_behind(tmp_path):
    store,_,body=fixture(tmp_path)
    entered=threading.Event();release=threading.Event();done=threading.Event()
    calls=[]
    class Runner:
        def run_stage(self,period,stage):
            calls.append(stage)
            if len(calls)==1:
                entered.set();assert release.wait(5)
            if stage=='order':raise RuntimeError('stage source unavailable')
            item=deepcopy(body['items'][stage]);item['updatedAt']=2
            return item
    original_finish=store.finish
    def finished(*args):original_finish(*args);done.set()
    store.finish=finished
    service=FrozenAnnualService(store,Runner())
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    refresh=lambda slot,**extra:client.post('/api/cockpit/publications/refresh',headers={'X-User-Account':'364'},json={'manual':True,'slotId':slot,'page':'analysis',**extra})
    # Visible cards and the rest of the page are not pulled into the round.
    r=refresh('shipment-risk-summary',visibleSlots=['opportunity-risk','quote-summary'])
    assert r.status_code==200 and entered.wait(2)
    assert calls==['shipment'] and store.job()['pendingStages']==[]
    # Two more cards join at the back, in click order; repeats do not duplicate.
    assert refresh('order-risk-summary').json()['queued'] is False
    assert refresh('bid-summary').status_code==200
    assert refresh('order-risk-summary').status_code==200
    assert store.job()['pendingStages']==['order','bid']
    # Scrolling (visibility priority) never reorders or drops queued cards.
    response=client.post('/api/cockpit/publications/priority',json={'page':'operations','visibleSlots':['quote-summary']})
    assert response.status_code==200
    assert store.job()['pendingStages']==['order','bid']
    release.set();assert done.wait(5)
    assert calls==['shipment','order','bid']
    current=store.read()
    assert current['items']['shipment']['updatedAt']==2 and current['items']['bid']['updatedAt']==2
    # Untouched cards keep their content; the failed card is cleared.
    assert current['items']['quotation']['updatedAt']==1 and current['items']['opportunity']['updatedAt']==1
    assert 'order' not in current['items']
    assert store.job()['status']=='partial'
    work=store.job()['stageProgress']
    assert set(work)=={'shipment','order','bid'}
    assert work['shipment']['status']=='completed'
    assert work['shipment']['finishedAt']>=work['shipment']['startedAt']
    assert work['order']['status']=='failed' and work['bid']['status']=='completed'
    failure=store.job()['failedStages'][0]
    assert failure['stage']=='order' and failure['code']=='RuntimeError'
    # Without a tailored explanation the dialog shows the redacted error itself.
    assert work['order']['error']==failure['message']==(
        '原因：后台分析未完成\n错误类型：RuntimeError\n错误信息：stage source unavailable\n'
        '结果：本轮未发布，卡片已清空，请稍后重试。')
    from bi_agent.cockpit.store import Store
    assert Store(store.path.parent/'history.sqlite3').list_diagnostics()[0]['diagnosticId']==failure['diagnosticId']


def test_manual_card_refresh_joins_the_running_round_at_the_back(tmp_path):
    store,_,_=fixture(tmp_path)
    service=FrozenAnnualService(store,lambda period:None)
    assert store.claim()
    service.round_account='364'
    service.pending=['shipment','combined']
    service.completed=['opportunity','opportunity-risk']
    service.active='shipment'
    service.phase='analysing'
    service._progress()

    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    path = '/api/cockpit/publications/refresh'
    body = {'manual': True, 'slotId': 'opportunity-risk', 'page': 'analysis'}
    assert client.post(path, json=body).status_code == 400
    assert client.post(path, json=body, headers={'X-User-Account':'365'}).status_code == 409
    response=client.post(path,headers={'X-User-Account':'364'},json={
        'manual':True,'slotId':'opportunity-risk','page':'analysis'}).json()

    assert response['queued'] is False and response['status']=='running'
    # Already-queued cards keep their place; a finished card can run again.
    assert service.pending==['shipment','combined','opportunity-risk']
    assert 'opportunity' in service.completed
    assert 'opportunity-risk' not in service.completed
    assert response['manualUpdate']['pendingStages']==['shipment','combined','opportunity-risk']
    assert response['manualUpdate']['activeStage']=='shipment'

    service.active='opportunity-risk'
    service.pending=['shipment']
    service._progress()
    assert client.post(path, json=body, headers={'X-User-Account':'364'}).status_code == 200
    assert service.pending==['shipment']


def test_frozen_card_analysis_can_generate_a_task_draft(tmp_path):
    from bi_agent.cockpit.router import build_cockpit_router, set_external_analysis_lookup

    store,_,body=fixture(tmp_path)
    item=deepcopy(body['items']['opportunity'])
    item.update(
        id='frozen-opportunity-risk',
        context=dict(stage='opportunity',slotId='opportunity-risk',period='2026',id=1,stageName='商机获取'),
        result=dict(
            cardContract='cockpit-cards-v1',summary='商机风险需要核查',limitations=[],
            causes=[dict(id='c1',kind='hypothesis',status='hypothesis',title='客户推进受阻',
                         description='项目进展提示需要核实',evidenceIds=['e1'],missingEvidence=[])],
            recommendations=[dict(id='a1',actionType='investigation',causeIds=['c1'],evidenceIds=['e1'],
                                   action='逐条核对战略客户商机进展',ownerRole='销售运营',deadlineDays=5,
                                   acceptance='形成客户、商机与下一步动作清单')],
        ),
        evidence=dict(facts=[dict(id='e1',label='事实e1')],records=[],
                      evidence=[dict(id='e1',claim='记录e1')],limitations=[]),
    )
    store.publish_stage('opportunity-risk',item)
    service=FrozenAnnualService(store)
    set_external_analysis_lookup(service.published_analysis)
    try:
        app=FastAPI()
        app.include_router(build_cockpit_router(lambda: str(tmp_path)))
        client=TestClient(app)
        response=client.post('/api/cockpit/analyses/frozen-opportunity-risk/draft',
                             json={'id':1,'recommendationIds':['a1']})
        assert response.status_code==200,response.text
        assert response.json()['status']=='draft'
        assert response.json()['analysisId']=='frozen-opportunity-risk'
    finally:
        set_external_analysis_lookup(None)


def test_failed_card_refresh_touches_no_other_card(tmp_path):
    store,_,body=fixture(tmp_path);calls=[];done=threading.Event()
    class Runner:
        def run_stage(self,period,stage):
            calls.append(stage)
            if stage=='combined':raise RuntimeError('No independent evidence available')
            item=deepcopy(body['items'][stage]);item['updatedAt']=3;return item
    original=store.finish
    def finished(*args):original(*args);done.set()
    store.finish=finished
    service=FrozenAnnualService(store,Runner())
    service.refresh('sales-shipment-issues','analysis')
    assert done.wait(10)
    assert calls==['combined']
    assert store.job()['status']=='failed'
    assert 'combined' not in store.read()['items']
    assert store.read()['items']['opportunity']['updatedAt']==1
    envelope=service.envelope(1)
    assert envelope['slots']['sales-shipment-issues']['status']=='missing'
    assert envelope['slots']['order-risk-summary']['status']=='ready'


def test_visibility_updates_and_page_reads_cannot_start_analysis(tmp_path):
    store,_,_=fixture(tmp_path);calls=[]
    service=FrozenAnnualService(store,lambda period:calls.append(period))
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    assert client.post('/api/cockpit/publications/priority',json={'slotId':'quote-summary'}).status_code==200
    assert client.post('/api/cockpit/publications/priority',json={'visibleSlots':['unknown']}).status_code==422
    assert client.get('/api/cockpit/ai-publications').status_code==200
    assert calls==[] and store.job()['status']=='idle'


def test_visibility_priority_leaves_the_queue_untouched(tmp_path):
    store,_,_=fixture(tmp_path);service=FrozenAnnualService(store,lambda p:None)
    store.claim()
    service.pending=['opportunity','order','combined']
    service.prioritize('sales-shipment-issues','analysis')
    service.prioritize(None,'analysis',['opportunity-risk'])
    assert service.pending==['opportunity','order','combined']
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    assert client.post('/api/cockpit/publications/priority',json={'visibleSlots':[{}]}).status_code==422


def test_legacy_cached_helper_can_limit_its_saved_input_set(monkeypatch):
    from types import SimpleNamespace
    from bi_agent.cockpit.refresh import RefreshManager
    cards={stage:{'id':stage} for stage in ('opportunity','order','shipment')}
    monkeypatch.setattr('bi_agent.cockpit.combined.published_period_stage_cards',lambda *a,**k:cards)
    manager=RefreshManager(None,SimpleNamespace(identity=lambda:'test'),None,None)
    assert manager._period_stage_cards(1,'2026')==cards
    manager.combined_fresh_stages={'order','opportunity'}
    assert set(manager._period_stage_cards(1,'2026'))=={'order','opportunity'}


def test_fixed_annual_ignores_legacy_whole_page_publication(tmp_path):
    store,_,_=fixture(tmp_path)
    service=FrozenAnnualService(store,lambda p:None)
    before=store.read()['version']
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    response=client.post('/api/cockpit/page',json={'id':1,'page':'analysis','analysisIds':{}})
    assert response.status_code==200 and response.json()['skipped'] is True
    assert response.json()['accepted'] is False
    assert store.read()['version']==before and store.job()['status']=='idle'


def test_manifest_is_lightweight_and_stages_have_conditional_versions(tmp_path):
    store,_,body=fixture(tmp_path)
    for item in body['items'].values():
        item['evidence']['facts']=[{'id':str(n),'label':'test','value':n,'claim':{'statement':'proof'*100}} for n in range(100)]
        item['evidence']['evidence']=[{'id':str(n),'definition':'proof'*100} for n in range(100)]
    store.publish(body)
    service=FrozenAnnualService(store)
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    full=client.get('/api/cockpit/ai-publications?id=1')
    manifest=client.get('/api/cockpit/ai-publications?id=1&format=manifest')
    assert len(manifest.content)<len(full.content)/10
    value=manifest.json()
    assert value['transport']=='stage-manifest-v1'
    assert all('payload' not in slot and 'lastSuccessfulPublication' not in slot for slot in value['slots'].values())
    stage=client.get('/api/cockpit/ai-publications/stages/shipment?id=1')
    assert stage.json()['evidence']['facts'][0]['value']==0
    assert all('evidence' not in slot['payload'] for slot in stage.json()['slots'].values())
    assert client.get('/api/cockpit/ai-publications/stages/shipment?id=1',headers={'If-None-Match':stage.headers['etag']}).status_code==304
    item=deepcopy(body['items']['order']);item['updatedAt']=5
    store.publish_stage('order',item)
    updated=client.get('/api/cockpit/ai-publications?id=1&format=manifest').json()
    assert updated['stageVersions']['shipment']==value['stageVersions']['shipment']
    assert updated['stageVersions']['order']!=value['stageVersions']['order']


def test_full_evidence_pages_reuse_the_canvas_renderer_and_escape_records(tmp_path):
    store,_,body=fixture(tmp_path)
    item=body['items']['shipment']
    item['evidence']['facts']=[{'id':'proof','label':'amount','value':42,'unit':'GWh','definition':'订单口径'}]
    item['evidence']['records']=[{'id':'R1','customer':'<script>alert(1)</script>','amount':12.5,'status':'超期'}]
    item['execution']={'durationSeconds':61.4}
    store.publish(body)
    service=FrozenAnnualService(store)
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    path=('/api/cockpit/ai-publications/stages/shipment/evidence'
          '?id=1&format=html&analysisId=shipment')
    response=client.get(path)
    assert response.status_code==200
    assert response.headers['content-type'].startswith('text/html')
    page=response.text
    assert '完整证据 · 发货' in page and '<table>' in page
    assert '&lt;script&gt;alert(1)&lt;/script&gt;' in page
    assert '<script>alert(1)</script>' not in page
    assert '1 分 1 秒' in page
    assert client.get(path.replace('analysisId=shipment','analysisId=outdated')).status_code==409


def test_stage_without_evidence_clears_only_its_own_card(tmp_path):
    store,_,body=fixture(tmp_path);calls=[];done=threading.Event()
    class Runner:
        def run_slot(self,period,stage):
            return self.run_stage(period,stage)
        def run_stage(self,period,stage):
            calls.append(stage)
            item=deepcopy(body['items'][stage]);item['updatedAt']=10
            if stage=='quotation':item['execution']={'stopReason':'stage_no_evidence'}
            return item
    original=store.finish
    def finish(*args):original(*args);done.set()
    store.finish=finish
    service=FrozenAnnualService(store,Runner())
    service.refresh('quote-summary','operations')
    assert done.wait(3)
    assert calls==['quotation']
    assert 'quotation' not in store.read()['items']
    assert store.read()['items']['combined']['updatedAt']==1
    assert 'quotation' not in store.job()['completedStages']
    assert store.job()['failedStages'][0]['stage']=='quotation'
    assert store.job()['heartbeatAt']>0


def test_page_wide_refresh_without_a_card_still_covers_every_stage(tmp_path):
    store,_,body=fixture(tmp_path);calls=[];done=threading.Event()
    class Runner:
        def run_stage(self,period,stage):
            calls.append(stage)
            item=deepcopy(body['items'][stage]);item['updatedAt']=7;return item
    original=store.finish
    def finish(*args):original(*args);done.set()
    store.finish=finish
    FrozenAnnualService(store,Runner()).refresh()
    assert done.wait(5)
    assert set(calls)==set(STAGES) and len(calls)==len(STAGES)


def test_full_evidence_is_read_on_demand_and_old_analysis_is_not_mislabelled(tmp_path):
    store,_,body=fixture(tmp_path)
    body['items']['combined']['evidence']['facts']=[{'id':'proof','label':'amount','value':42,'claim':{'statement':'full original proof'}}]
    store.publish(body)
    service=FrozenAnnualService(store)
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    path='/api/cockpit/ai-publications/stages/combined/evidence?id=1&analysisId=combined'
    response=client.get(path)
    assert response.status_code==200
    assert response.json()['evidence']['facts'][0]['claim']['statement']=='full original proof'
    assert client.get(path.replace('analysisId=combined','analysisId=outdated')).status_code==409
    assert store.job()['status']=='idle'


def test_stopped_round_does_not_leave_cards_looking_running(tmp_path):
    store,_,_=fixture(tmp_path)
    assert store.claim()
    store.progress(stageProgress={'shipment':dict(status='running',phase='analysing',startedAt=1),
                                  'bid':dict(status='queued',queuedAt=1)})
    store.finish('failed','restart')
    job=store.job()
    assert all(work['status']=='failed' and work['finishedAt']>1 for work in job['stageProgress'].values())


def test_opportunity_risk_publishes_without_replacing_shared_opportunity_card(tmp_path):
    store,_,body=fixture(tmp_path)
    shared=store.read()['items']['opportunity']
    independent=deepcopy(shared)
    independent.update(id='opportunity-v2-independent',updatedAt=2)
    independent['context']=dict(independent['context'],slotId='opportunity-risk')
    independent['result']=dict(independent['result'],summary='商机 V2 独立规则结果')
    store.publish_stage('opportunity-risk',independent)

    release=store.read()
    assert release['items']['opportunity']['id']=='opportunity'
    value=FrozenAnnualService(store).envelope(1)
    risk=value['slots']['opportunity-risk']
    coverage=value['slots']['opportunity-coverage-note']
    assert risk['publicationKey']=='opportunity-risk'
    assert risk['payload']['id']=='opportunity-v2-independent'
    assert coverage['publicationKey']=='opportunity'
    assert coverage['payload']['id']=='opportunity'
    manifest,_=FrozenAnnualService(store).compact_publications(1)
    assert 'opportunity-risk' in manifest['stageVersions']
    assert 'opportunity' in manifest['stageVersions']
    client=TestClient(FrozenCockpitSurface(FastAPI(),FrozenAnnualService(store)))
    evidence=client.get('/api/cockpit/ai-publications/stages/opportunity-risk/evidence',
                        params={'id':1,'analysisId':'opportunity-v2-independent'}).json()
    assert evidence['analysisId']=='opportunity-v2-independent'


def test_manual_refresh_runs_the_independent_slot_without_touching_shared_stage(tmp_path):
    store,_,body=fixture(tmp_path)
    calls=[];done=threading.Event()
    class Runner:
        def run_slot(self,period,stage):
            if stage!='opportunity-risk':
                return self.run_stage(period,stage)
            calls.append(stage)
            item=deepcopy(body['items']['opportunity'])
            item.update(id='independent',updatedAt=9)
            item['context']=dict(item['context'],slotId='opportunity-risk')
            return item
        def run_stage(self,period,stage):
            item=deepcopy(body['items'][stage]);item['updatedAt']=9
            return item
    original=store.finish
    def finish(*args):original(*args);done.set()
    store.finish=finish
    service=FrozenAnnualService(store,Runner())
    service.refresh('opportunity-risk','analysis')
    assert done.wait(3)
    assert calls==['opportunity-risk']
    release=store.read()['items']
    assert release['opportunity-risk']['id']=='independent'
    assert release['opportunity']['id']=='opportunity'


def test_independent_and_shared_opportunity_publications_never_replace_each_other(tmp_path):
    store,_,body=fixture(tmp_path)
    shared=deepcopy(body['items']['opportunity'])
    independent=deepcopy(shared)
    independent.update(id='opportunity-v2-independent',updatedAt=20)
    independent['context']=dict(independent['context'],slotId='opportunity-risk')
    independent['result']=dict(independent['result'],summary='专用卡结果')

    # Dedicated first, shared later: the later shared timestamp must not become
    # the dedicated card's payload.
    store.publish_stage('opportunity-risk',independent)
    shared_later=deepcopy(shared)
    shared_later.update(id='shared-later',updatedAt=30)
    shared_later['result']=dict(shared_later['result'],summary='共享卡结果')
    store.publish_stage('opportunity',shared_later)
    slots=FrozenAnnualService(store).envelope(1)['slots']
    assert slots['opportunity-risk']['payload']['id']=='opportunity-v2-independent'
    assert slots['opportunity-coverage-note']['payload']['id']=='shared-later'

    # Shared first, dedicated later: the dedicated publication remains scoped
    # to opportunity-risk and replaces only its own card.
    dedicated_later=deepcopy(independent)
    dedicated_later.update(id='opportunity-v2-later',updatedAt=40)
    dedicated_later['result']=dict(dedicated_later['result'],summary='专用卡新结果')
    store.publish_stage('opportunity-risk',dedicated_later)
    slots=FrozenAnnualService(store).envelope(1)['slots']
    assert slots['opportunity-risk']['payload']['id']=='opportunity-v2-later'
    assert slots['opportunity-coverage-note']['payload']['id']=='shared-later'


def test_independent_card_refresh_targets_only_its_own_slot(tmp_path):
    store,_,_=fixture(tmp_path)
    service=FrozenAnnualService(store,lambda period:None)
    assert service.priority_order('opportunity-risk','analysis')==['opportunity-risk']
    page_order=service.priority_order(None,'analysis')
    assert 'opportunity-risk' in page_order
    assert 'opportunity' in page_order


def test_stage_failure_message_prefers_public_reason_and_redacts_raw_errors():
    from bi_agent.cockpit.frozen import stage_failure_message
    from bi_agent.cockpit.opportunity_v2 import OpportunityV2ModelUnavailable
    exc=OpportunityV2ModelUnavailable('模型分析未完成，本轮不发布商机卡片')
    exc.public_message='模型调用中断：模型未返回完整文本。'
    assert stage_failure_message(exc)=='模型调用中断：模型未返回完整文本\n结果：本轮未发布，卡片已清空，请稍后重试。'
    generic=stage_failure_message(RuntimeError('db password=hunter2 connect failed'))
    assert generic.splitlines()[:2]==['原因：后台分析未完成','错误类型：RuntimeError']
    assert 'connect failed' in generic and 'hunter2' not in generic


def test_unseeded_store_opens_empty_and_publishes_stages_one_by_one(tmp_path):
    (tmp_path/'seeded').mkdir();seeded,_,body=fixture(tmp_path/'seeded')
    store=FrozenAnnualStore(tmp_path/'release.db',tmp_path/'absent.json')
    release=store.read()
    assert release['items']=={} and len(release['period'])==4
    service=FrozenAnnualService(store,lambda period:None)
    envelope=service.envelope(1)
    assert (envelope['readyCount'],envelope['missingCount'])==(0,envelope['expectedCount'])
    assert all(slot['status']=='missing' and slot['payload'] is None for slot in envelope['slots'].values())
    manifest,groups=service.compact_publications(1)
    assert manifest['stageVersions']=={} and groups=={}
    client=TestClient(FrozenCockpitSurface(FastAPI(),service))
    assert client.get('/api/cockpit/ai-publications/stages/order',params={'id':1}).status_code==404
    item=deepcopy(body['items']['order']);item['context']['period']=release['period']
    store.publish_stage('order',item)
    envelope=service.envelope(1)
    ready={sid for sid,slot in envelope['slots'].items() if slot['status']=='ready'}
    assert ready and all(envelope['slots'][sid]['stage']=='order' for sid in ready)
    assert envelope['readyCount']==len(ready)
    assert client.get('/api/cockpit/ai-publications/stages/order',params={'id':1}).status_code==200
    # A restart keeps the partial release instead of resetting it.
    assert FrozenAnnualStore(store.path,None).read()['items'].keys()=={'order'}


def test_delivered_seed_must_still_cover_every_stage(tmp_path):
    _,seed,body=fixture(tmp_path)
    body['items'].pop('order')
    partial=tmp_path/'partial.json';partial.write_text(json.dumps(body))
    import pytest
    with pytest.raises(ValueError):
        FrozenAnnualStore(tmp_path/'other.db',partial)


def test_failed_stage_publishes_expandable_details(tmp_path):
    store,_,body=fixture(tmp_path);done=threading.Event()
    class Runner:
        def run_stage(self,period,stage):
            if stage=='order':
                failure=RuntimeError('order source password=hunter2 unavailable')
                failure.public_message='原因：订单接收环节分析没有产出可发布的卡片'
                failure.public_details=[dict(title='调用过程',lines=['第 1 次 · 生成分析'])]
                raise failure
            return deepcopy(body['items'][stage])
    original=store.finish
    def finished(*args):original(*args);done.set()
    store.finish=finished
    FrozenAnnualService(store,Runner()).refresh()
    assert done.wait(5)
    work=store.job()['stageProgress']['order']
    titles=[section['title'] for section in work['errorDetails']]
    assert titles==['调用过程','程序异常']
    program='\n'.join(work['errorDetails'][-1]['lines'])
    assert '异常类型：RuntimeError' in program and '失败阶段：stage_execution' in program
    assert '出错位置：' in program and 'run_stage' in program
    assert 'hunter2' not in program


def test_store_follows_the_configured_business_year_without_deleting_history(tmp_path, monkeypatch):
    import sqlite3
    store,seed,body=fixture(tmp_path)
    old_version=store.read()['version']
    assert store.read()['period']=='2026'
    # A data directory created under 2026 now runs with the 2025 business year.
    monkeypatch.setenv('COCKPIT_BUSINESS_YEAR','2025')
    reopened=FrozenAnnualStore(store.path,seed)
    current=reopened.read()
    assert current['period']=='2025' and current['items']=={}
    assert '2026 切换为 2025' in current['basis']
    with sqlite3.connect(store.path) as db:
        versions={row[0] for row in db.execute('SELECT version FROM annual_releases')}
    assert old_version in versions  # the 2026 release is kept
    # Refresh rounds analyse the configured year.
    assert FrozenAnnualService(reopened,lambda p:None).envelope(1)['requestedPeriod']=='2025'
    # Reopening with the same year changes nothing.
    again=FrozenAnnualStore(store.path,seed).read()
    assert again['version']==current['version']


def test_year_switch_uses_the_delivered_seed_when_it_matches(tmp_path, monkeypatch):
    store,seed,body=fixture(tmp_path)
    for item in body['items'].values():
        item['context']['period']='2025'
    body['period']='2025'
    seed_2025=tmp_path/'seed-2025.json';seed_2025.write_text(json.dumps(body))
    monkeypatch.setenv('COCKPIT_BUSINESS_YEAR','2025')
    current=FrozenAnnualStore(store.path,seed_2025).read()
    assert current['period']=='2025' and set(current['items'])==set(STAGES)
