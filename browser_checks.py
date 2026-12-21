"""Offline Chromium regression checks for public fictional records only.
Install Playwright and its Chromium runtime, then run python browser_checks.py.
"""
from pathlib import Path
import hashlib
import os
import sqlite3
import tempfile
import zipfile
import json
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parent

def run(browser,tmp):
    errors=[]
    def tab(width=1300):
        p=browser.new_page(offline=True,accept_downloads=True,viewport={"width":width,"height":875})
        p.on("pageerror",lambda err: errors.append(str(err)))
        p.set_default_timeout(5000)
        return p
    def save(page,selector,name):
        with page.expect_download() as event:
            page.click(selector)
        event.value.save_as(tmp/name)
        return tmp/name
    def fits(page):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    def sign(page):
        page.click("#signatureDemo summary")
        page.click("#sampleSign")
        page.click("#sampleCheck")
        expect(page.locator("#signatureState")).to_contain_text("Verified.")
        page.click("#sampleChange")
        page.click("#sampleCheck")
        expect(page.locator("#signatureState")).to_contain_text("Not verified.")
        page.click("#sampleChange")
        page.click("#sampleCheck")
        expect(page.locator("#signatureState")).to_contain_text("Verified.")
        fits(page)
    with zipfile.ZipFile(ROOT/"Sample-kit.zip") as z:
        assert z.testzip() is None and not any(n.endswith('.vkey') for n in z.namelist())
        for path in z.namelist():
            assert (tmp/path).resolve().is_relative_to(tmp)
        z.extractall(tmp)
    company=tab()
    url=(ROOT/'index.html').as_uri()
    quick=tab(375)
    quick.goto(url+'#customers')
    quick.click('#easyStart')
    expect(quick.locator('[data-pick]')).to_have_count(10)
    quick.fill('.quick-filter input','002')
    quick.click('[data-pick="C-002"]')
    assert quick.locator('#jaConfirm').count()==0
    quickkey=save(quick,'#setupKey','quick.vkey')
    assert quickkey.stat().st_size==96
    invalidkey=tmp/'wrong.vkey'
    invalidkey.write_text(chr(0x2800)*32)
    quick.set_input_files('#practiceVkey',invalidkey)
    expect(quick.locator('#jaMessage')).to_contain_text('Data locked')
    firstzip=save(quick,'#setupZip','first-login.zip')
    otherzip=tmp/'C-001'/'C-001-r1.zip'
    for items in [[otherzip,quickkey],[firstzip,invalidkey],[quickkey,quickkey],[firstzip,firstzip]]:
        quick.set_input_files('#practiceVkey',items)
        expect(quick.locator('#jaMessage')).to_contain_text('Select the matching ZIP')
        expect(quick.locator('#selectPracticeKey')).to_be_enabled()
        assert not quick.locator('#jaConfirm').count()
    quick.set_input_files('#practiceVkey',quickkey)
    expect(quick.locator('#selectPracticeKey')).to_have_text('Choose six-file ZIP')
    assert not quick.locator('#jaConfirm').count()
    quick.set_input_files('#practiceVkey',firstzip)
    quick.click('#jaConfirm')
    expect(quick.locator('#jaHint')).to_contain_text('locked')
    saved=save(quick,'#easySave','saved.zip')
    # ZIP containers may differ in metadata. Compare all six entries.
    with zipfile.ZipFile(saved) as held,zipfile.ZipFile(tmp/'C-002'/'C-002-r1.zip') as known:
        assert len(held.namelist())==6 and set(held.namelist())==set(known.namelist())
        for part in known.namelist():
            assert held.read(part)==known.read(part)
    quick.click('#jaOut')
    quick.reload()
    for incomplete in [saved,quickkey,[saved,invalidkey]]:
        quick.set_input_files('#quickFile',incomplete)
        expect(quick.locator('#jaMessage')).to_contain_text('Could not open')
        assert not quick.locator('#jaConfirm').count()
    quick.set_input_files('#quickFile',[saved,quickkey])
    expect(quick.locator('#jaBody')).to_contain_text('Ethan Brooks')
    for action in ['jaConfirm','jaRead','jaConfirm']:
        quick.click('#'+action)
    expect(quick.locator('.ja-record .ja-panel')).to_have_count(4)
    fits(quick)
    for action in ['jaClose','jaSign','jaConfirm','jaVerify']:
        quick.click('#'+action)
    expect(quick.locator('#jaMessage')).to_contain_text('Verified.')
    quick.click('#jaChange')
    quick.click('#jaVerify')
    expect(quick.locator('#jaMessage')).to_contain_text('Not verified.')
    quick.click('#jaBack')
    quick.click('#jaOut')
    wrong=tmp/'incomplete.zip'
    wrong.write_bytes(saved.read_bytes()[:-12])
    quick.set_input_files('#quickFile',wrong)
    expect(quick.locator('#jaMessage')).to_contain_text('Could not open')
    expect(quick.locator('#jaConfirm')).to_have_count(0)
    quick.goto(url+'#login');quick.click('#jaEnroll')
    quick.set_input_files('#practiceVkey',invalidkey)
    expect(quick.locator('#jaMessage')).to_contain_text('Data locked')
    manualkey=save(quick,'#setupKey','manual.vkey')
    manualzip=save(quick,'#setupZip','manual.zip')
    quick.set_input_files('#practiceVkey',manualzip)
    expect(quick.locator('#jaMessage')).to_contain_text('Select the matching ZIP')
    expect(quick.locator('#selectPracticeKey')).to_have_text('Choose ZIP + .vkey')
    assert not quick.locator('#jaLogin').count()
    quick.set_input_files('#practiceVkey',manualzip)
    expect(quick.locator('#selectPracticeKey')).to_have_text('Choose .vkey')
    assert not quick.locator('#jaLogin').count()
    quick.set_input_files('#practiceVkey',[manualzip,manualkey])
    print('PASS explicit quick and full setup inputs, missing ZIP or key, foreign and duplicate selections.')
    for btn in ['jaLogin','jaApprove','jaConfirm','jaRedeem','jaRead','jaApprove','jaConfirm']:
        quick.click('#'+btn)
    expect(quick.locator('.ja-record .ja-panel')).to_have_count(4)
    quick.close()
    keys=[]
    company.goto(url+'#workspace')
    assert company.locator("#list button").count()==10
    for i in range(1,11):
        uid=f'C-{i:03d}'
        page=tab(360 if i%2==1 else 1280)
        folder=tmp/uid
        share=folder/(uid+'-r1.vdb')
        parts=folder/(uid+'-r1.zip')
        company.click('[data-customer="'+uid+'"]')
        vkey=save(company,'#getVkey',uid+'.vkey')
        assert all(other.read_bytes()!=vkey.read_bytes() for other in keys)
        keys.append(vkey)
        assert all(0x2800<=ord(ch)<=0x28ff for ch in vkey.read_text())
        html=save(company,"#personal",uid+"-page.html")
        assert html.read_bytes()==(folder/"first.html").read_bytes()
        assert save(company,"#share",uid+"-export.vdb").read_bytes()==share.read_bytes()
        assert company.input_value('#account')==str(i-1)
        page.goto(html.as_uri())
        assert page.is_disabled('#open') and page.inner_text('#person')=='Data locked'
        page.set_input_files('#inputs',[share,parts])
        expect(page.locator('#feedback')).to_contain_text('separate .vkey')
        assert page.is_disabled('#open') and page.inner_text('#person')=='Data locked'
        page.set_input_files('#keyInput',quickkey if i!=2 else keys[0])
        expect(page.locator('#feedback')).to_contain_text('Data locked')
        assert page.is_disabled('#open')
        page.set_input_files('#inputs',[share,parts,vkey])
        expect(page.locator('#open')).to_be_enabled()
        page.click('#forgetVkey');assert page.is_disabled('#open')
        page.set_input_files('#keyInput',vkey)
        expect(page.locator('#open')).to_be_enabled()
        for j in range(6):
            page.locator('#pieces button').nth(j).click()
            assert page.is_disabled('#open') and page.is_disabled('#zip')
            page.click('#restore')
        page.click('#open')
        for j in range(4):
            page.click(f'[data-tab="{j}"]')
            assert page.locator('#fields select').count()==3
        sign(page)
        page.click('#close')
        assert page.inner_text('#sampleDocument')=='' and page.is_disabled('#sampleCheck')
        page.locator('#pieces button').first.click()
        page.set_input_files('#inputs',share)
        expect(page.locator('#feedback')).to_contain_text('1 more')
        assert page.is_disabled('#open')
        if i!=1:
            page.close()
            continue
        first=page
        with zipfile.ZipFile(parts) as archive:
            assert len(archive.namelist())==6
            for f in archive.namelist():
                assert Path(f).name==f
            archive.extractall(tmp/'parts')
        files=sorted((tmp/'parts').glob('*.dot'))
        page.set_input_files('#inputs',files+[vkey])
        expect(page.locator('#open')).to_be_enabled()
        page.set_input_files('#inputs',tmp/'C-002/C-002-r1.zip')
        expect(page.locator('#feedback')).to_contain_text('Wrong customer')
        assert page.is_disabled('#open') and page.is_hidden('#restore')
        page.set_input_files('#inputs',[files[0]]*2)
        expect(page.locator('#feedback')).to_contain_text('Duplicate')
        assert page.is_disabled('#open')
        bad=tmp/'damaged.zip'
        damaged=bytearray(parts.read_bytes());damaged[60]^=1;bad.write_bytes(damaged)
        page.set_input_files('#inputs',bad)
        expect(page.locator('#feedback')).to_have_class('feedback bad')
        page.wait_for_function("!working")
        assert page.is_disabled('#open')
        for pos,file in enumerate(files):
            page.set_input_files('#inputs',file)
            expect(page.locator('#partCount')).to_contain_text(str(pos+1)+' of 6')
        assert page.is_disabled('#open')
        page.set_input_files('#keyInput',vkey)
        page.click('#open')
        page.fill('#note','Fictional update')
        page.click('#add')
        page.click('#save')
        expect(page.locator('#feedback')).to_contain_text('Revision 2 saved')
        newzip=save(page,'#zip','updated.zip')
        revision=save(page,'#share','updated.vdb')
        page.set_input_files('#inputs',[share,parts])
        expect(page.locator('#feedback')).to_contain_text('older or conflicts')
        assert page.is_disabled('#open')
        page.set_input_files('#inputs',[revision,newzip,vkey])
        page.click('#open')
        expect(page.locator('#entries')).to_contain_text('Fictional update')
        page.click('#close')
    first.close()
    print('All ten personal downloads match. PASS 10 separate keys, missing, removed and wrong keys, login, 60 missing parts, 40 views, 10 signature exercises and import checks.')
    company.click('#clearSample')
    company.click('[data-nav=database]');expect(company.locator('#database')).to_be_visible()
    company.set_input_files('#dbInput',tmp/'V.DB')
    company.click('#yes')
    expect(company.locator('#dbNotice')).to_contain_text('V.DB loaded')
    company.click('[data-nav=workspace]');expect(company.locator('#workspace')).to_be_visible()
    assert company.is_disabled('#open')
    company.click('#useFixture')
    assert company.is_disabled('#open')
    company.set_input_files('#keyInput',keys[int(company.input_value('#account'))])
    company.click('#open');sign(company);company.click('#close')
    company.click('[data-nav=database]');expect(company.locator('#database')).to_be_visible()
    company.select_option('#account','5')
    company.click('[data-nav=workspace]');expect(company.locator('#workspace')).to_be_visible()
    company.click('#reset');company.click('#yes')
    expect(company.locator('#account')).to_have_value('0')
    company.click('[data-nav=database]');expect(company.locator('#database')).to_be_visible()
    fingerprint=hashlib.sha256(revision.read_bytes()).hexdigest()
    def accept(msg):
        company.set_input_files('#incoming',revision)
        expect(company.locator('#acceptStatus')).to_contain_text(msg)
    accept('Paste the complete')
    company.fill('#expected','0'*64)
    accept('Fingerprint mismatch')
    company.select_option('#account','1')
    assert company.input_value('#expected')==''
    company.fill('#expected',fingerprint);accept('Wrong customer')
    company.select_option('#account','0')
    company.fill('#expected',fingerprint)
    company.set_input_files('#incoming',revision);company.click('#cancel')
    assert company.inner_text('#dbRows tbody tr:first-child td:nth-child(3)')=='r1'
    company.set_input_files('#incoming',revision);company.click('#yes')
    expect(company.locator('#acceptStatus')).to_contain_text('Accepted C-001 revision 2')
    company.fill('#expected',fingerprint)
    accept('Stale')
    company.set_input_files('#dbInput',tmp/'V.DB')
    expect(company.locator('#dbNotice')).to_contain_text('Snapshot refused')
    snapshot=save(company,'#exportDB','current.DB')
    with sqlite3.connect(snapshot.as_uri()+"?mode=ro",uri=True) as db:
        assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
        assert db.execute('select count(*) from company').fetchone()[0]==10
        assert db.execute("select revision from company where customer_id='C-001'").fetchone()[0]==2
    company.click('[data-mode=linked]')
    company.click('#useExisting')
    assert company.locator('#dbRows tbody tr').count()==10
    assert 'matched' in save(company,'#joinedExport','linked.csv').read_text()
    invalid=tmp/'invalid.csv'
    invalid.write_text("customer_id,plan,branch\nC-001,Basic,Main\nC-001,Extra,Main\n")
    company.set_input_files('#csvInput',invalid)
    expect(company.locator('#dbNotice')).to_contain_text('Duplicate')
    company.reload();company.click('[data-nav=database]');expect(company.locator('#database')).to_be_visible()
    company.set_input_files('#dbInput',snapshot);company.click('#yes')
    expect(company.locator('#dbNotice')).to_contain_text('V.DB loaded')
    company.click('[data-nav=workspace]');expect(company.locator('#workspace')).to_be_visible()
    assert company.is_disabled('#open')
    company.set_input_files('#inputs',[newzip,keys[0]]);company.click('#open')
    company.click('[data-tab="3"]')
    expect(company.locator('#entries')).to_contain_text('Fictional update')
    company.click('#close')
    for width in (320,360,768,1280):
        company.set_viewport_size(dict(width=width,height=830))
        for nav in ['guide','database','login','workspace','customers']:
            company.click('[data-nav='+nav+']');expect(company.locator('#'+nav)).to_be_visible()
            fits(company)
    assert not errors,errors
    company.close()
    print('PASS snapshot, customer reset, update confirmation and replay, CSV, SQLite and four responsive widths.')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp,sync_playwright() as w:
        browser=w.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE'))
        run(browser,Path(tmp))
        browser.close()
