import { useEffect, useRef, useState } from 'react'
import Orb from './Orb.jsx'

const MAX_LENGTH = 100000
const VERDICTS = ['Supported', 'Partially Supported', 'Not Supported']
const tone = v => v === 'Supported' ? 'supported' : v === 'Partially Supported' ? 'partial' : 'unsupported'
const stagger = (i, step = 70) => ({ '--rd': `${i * step}ms` })

const FAQS = [
  { q: 'Is my data sent anywhere?', a: 'No. The check runs in the local application you open; nothing is uploaded to an external AI or analytics service.' },
  { q: 'What counts as a claim?', a: 'A claim is an independent factual statement extracted from your AI answer. Each one is matched against the most relevant sentence in your reference document.' },
  { q: 'How are verdicts decided?', a: 'Supported at 80% or higher key-term coverage with matching facts; partial from 40%; unsupported below that or on direct wording conflicts.' },
  { q: 'Can I export the results?', a: 'Yes. Export the full claim-level audit as JSON from the results section after an analysis completes.' },
  { q: 'Does it understand paraphrases?', a: 'It is rule-based, not semantic understanding. Paraphrases, pronouns and complex grammar may be misclassified.' },
]

function useScrollReveal() {
  useEffect(() => {
    const io = new IntersectionObserver(entries => {
      entries.forEach(entry => entry.target.classList.toggle('in-view', entry.isIntersecting))
    }, { threshold: 0.16, rootMargin: '0px 0px -10% 0px' })
    const observeAll = node => node.querySelectorAll?.('.reveal').forEach(el => io.observe(el))
    observeAll(document)
    const mo = new MutationObserver(mutations => {
      for (const mutation of mutations) for (const node of mutation.addedNodes) {
        if (!(node instanceof HTMLElement)) continue
        if (node.matches('.reveal')) io.observe(node)
        observeAll(node)
      }
    })
    mo.observe(document.body, { childList: true, subtree: true })
    return () => { io.disconnect(); mo.disconnect() }
  }, [])
}

const icons = {
  file: <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8"/></>,
  answer: <><path d="M21 11.5a8.4 8.4 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.4 8.4 0 0 1-3.8-.9L3 21l1.9-5.7A8.4 8.4 0 0 1 4 11.5a8.5 8.5 0 0 1 4.7-7.6A8.4 8.4 0 0 1 12.5 3h.5a8.5 8.5 0 0 1 8 8z"/><path d="M8 12h8"/></>,
  upload: <><path d="M12 16V3m-5 5 5-5 5 5M4 16v4h16v-4"/></>,
  reset: <><path d="M3 12a9 9 0 1 0 2.6-6.4L3 8M3 3v5h5"/></>,
  arrow: <><path d="M5 12h14m-6-6 6 6-6 6"/></>,
  down: <path d="m6 9 6 6 6-6"/>,
  check: <path d="m5 12 4 4L19 6"/>,
  cross: <path d="m6 6 12 12M18 6 6 18"/>,
  alert: <><path d="M12 3 2.5 20h19L12 3Z"/><path d="M12 9v4m0 3h.01"/></>,
  spark: <><path d="m12 2 2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2L12 2Z"/><path d="m20 2 .7 2.3L23 5l-2.3.7L20 8l-.7-2.3L17 5l2.3-.7L20 2Z"/></>,
  shield: <><path d="M12 22c6-3 9-6.7 9-12V5l-9-3-9 3v5c0 5.3 3 9 9 12Z"/><path d="m8 12 3 3 5-6"/></>,
  download: <><path d="M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4"/></>,
  info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></>,
  layers: <><path d="m12 2 10 5-10 5L2 7l10-5Zm-10 10 10 5 10-5M2 17l10 5 10-5"/></>,
  terminal: <><rect x="3" y="4" width="18" height="16" rx="2"/><path d="m7 9 3 3-3 3m6 0h4"/></>,
}
function Icon({ name, size = 18, ...rest }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...rest}>{icons[name]}</svg>
}
function Mark() {
  return <span className="brand-mark" aria-hidden="true"><svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="15" stroke="#e0bd8a" strokeWidth=".9"/><path d="m18 3 15 15-15 15L3 18 18 3Z" stroke="#b97946" strokeWidth=".9"/><path d="m12 18.5 4.2 4.2L24.5 14" stroke="#f6debc" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/></svg></span>
}

function Editor({ title, type, value, onChange, placeholder, onError, disabled }) {
  const file = useRef(null)
  const count = value.trim() ? value.trim().split(/\s+/).length : 0
  async function importFile(event) {
    const selected = event.target.files?.[0]
    if (!selected) return
    try {
      if (selected.size > 450000) throw new Error('This file is too large. Choose a text file under 450 KB.')
      const text = await selected.text()
      if (text.length > MAX_LENGTH) throw new Error('Text must be at most 100,000 characters.')
      onChange(text)
    } catch (err) {
      onError(err.message)
    } finally { event.target.value = '' }
  }
  return <section className="editor-card">
    <div className="editor-heading">
      <span className="editor-icon"><Icon name={type === 'reference' ? 'file' : 'answer'} size={20}/></span>
      <div><label htmlFor={type}>{title}</label><p>{type === 'reference' ? 'Source of truth' : 'Claims to evaluate'}</p></div>
      <button type="button" className="small-button" onClick={() => file.current.click()} disabled={disabled}><Icon name="upload" size={15}/> <span>Upload</span><span className="sr-only"> {title}</span></button>
      <input ref={file} type="file" accept=".txt,.md,.text,text/plain,text/markdown" onChange={importFile} hidden />
    </div>
    <textarea id={type} rows={6} value={value} onChange={event => onChange(event.target.value)} placeholder={placeholder} maxLength={MAX_LENGTH} disabled={disabled} spellCheck="false"/>
    <div className="editor-foot"><span>{count.toLocaleString()} words</span><span>{value.length.toLocaleString()} / {MAX_LENGTH.toLocaleString()} characters</span></div>
  </section>
}

function VerdictPill({ verdict }) {
  return <span className={`verdict-pill ${tone(verdict)}`}><Icon name={verdict===VERDICTS[0]?'check':verdict===VERDICTS[1]?'alert':'cross'} size={14}/>{verdict}</span>
}

function ValueList({ label, values, kind }) {
  return <div className="fact-group"><span>{label}</span>
    <div>{values?.length ? values.map((value,i)=><span className={`fact-value ${kind||''}`} key={i}>{value}</span>) : <span className="empty-value">None</span>}</div>
  </div>
}

function ClaimCard({ result, index }) {
  return <article className={`claim-card ${tone(result.verdict)}`} style={{animationDelay:`${Math.min(index,8)*60}ms`}}>
    <div className="claim-head"><span className="claim-index">Claim {index+1}</span><VerdictPill verdict={result.verdict}/></div>
    <div className="comparison">
      <div><div className="micro-label"><Icon name="answer" size={15}/> AI claim</div><p>{result.claim}</p></div>
      <div><div className="micro-label"><Icon name="file" size={15}/> Best reference evidence</div><p>{result.evidence || 'No matching reference sentence found.'}</p></div>
    </div>
    <div className="explanation">{result.explanation}</div>
    {result.contradiction && <div className="contradiction"><Icon name="alert" size={19}/><div><strong>Contradiction detected</strong><p>{result.contradiction_reason}</p></div></div>}
    <details className="claim-details">
      <summary><span>Fact comparison</span><span className="detail-hint">{Math.round(result.coverage*100)}% term coverage <Icon name="down" size={15}/></span></summary>
      <div className="detail-body">
        <div className="metric-row"><div><span>Key-term coverage</span><strong>{Math.round(result.coverage*100)}%</strong></div><div className="coverage-track"><div style={{width:`${result.coverage*100}%`}}/></div><div><span>Jaccard similarity</span><strong>{Math.round(result.similarity*100)}%</strong></div></div>
        <div className="fact-grid">
          <ValueList label="Matched numbers" values={result.matched_numbers} kind="good"/>
          <ValueList label="Unmatched numbers" values={result.mismatched_numbers} kind="bad"/>
          <ValueList label="Evidence numbers" values={result.evidence_numbers}/>
          <ValueList label="Matched dates / years" values={result.matched_dates} kind="good"/>
          <ValueList label="Unmatched dates / years" values={result.mismatched_dates} kind="bad"/>
          <ValueList label="Evidence dates / years" values={result.evidence_dates}/>
          <ValueList label="Missing entity terms" values={result.missing_entities} kind="bad"/>
        </div>
      </div>
    </details>
  </article>
}

function Results({ report }) {
  const [filter,setFilter]=useState('All')
  const [expanded,setExpanded]=useState(false)
  useEffect(()=>{setFilter('All');setExpanded(false)},[report])
  if (!report) return null
  const summary=report.summary
  const counts=summary.verdict_counts
  const filtered=report.results.map((result,index)=>({result,index})).filter(({result})=>filter==='All'||result.verdict===filter)
  const download = () => {
    const blob=new Blob([JSON.stringify(report,null,2)],{type:'application/json'})
    const url=URL.createObjectURL(blob)
    const link=document.createElement('a');link.href=url;link.download='grounded-or-not-report.json';link.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  return <section className="results" id="results" aria-labelledby="results-title">
    <div className="section-heading"><div><span className="eyebrow"><span className="tiny-diamond"/> AUDIT COMPLETE</span><h2 id="results-title">The evidence speaks.</h2></div><button className="secondary-button" onClick={download}><Icon name="download"/> Export JSON</button></div>
    <div className="summary-card">
      <div className="summary-verdict"><span className="micro-label">Overall verdict</span><VerdictPill verdict={report.overall_verdict}/><p>{summary.total_claims} {summary.total_claims===1?'claim':'claims'} evaluated · {summary.contradictions} {summary.contradictions===1?'contradiction':'contradictions'}</p></div>
      <div className="summary-counts">
        {VERDICTS.map(v=><div key={v} className={`summary-stat ${tone(v)}`}><span>{v}</span><strong>{counts[v]}</strong></div>)}
      </div>
      <div className="breakdown" aria-label="Verdict distribution">
        {summary.total_claims ? VERDICTS.map(v=><div key={v} title={`${v}: ${counts[v]}`} className={tone(v)} style={{width:`${counts[v]/summary.total_claims*100}%`}}/>) : <div className="breakdown-empty"/>}
      </div>
    </div>
    <div className="filter-row" role="group" aria-label="Filter claims">
      {['All',...VERDICTS].map(v=><button key={v} className={`filter ${filter===v?'selected':''}`} aria-pressed={filter===v} onClick={()=>setFilter(v)}>{v==='All'?'All claims':v}<span>{v==='All'?summary.total_claims:counts[v]}</span></button>)}
    </div>
    <div className="claim-list">{filtered.length?filtered.map(({result,index})=><ClaimCard key={index} result={result} index={index}/>):<div className="nothing">No claims in this category.</div>}</div>
    <section className="missing">
      <button className="missing-heading" aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}><span className="missing-icon"><Icon name="layers" size={21}/></span><div><strong>Important facts missing from the answer</strong><span>{report.missing_facts.length} unmatched factual {report.missing_facts.length===1?'sentence':'sentences'}</span></div><Icon name="down" className={expanded?'flipped':''}/></button>
      {expanded && <div className="missing-content">{report.missing_facts.length?<ul>{report.missing_facts.map((fact,index)=><li key={index}>{fact}</li>)}</ul>:<p>No missing factual sentences detected.</p>}</div>}
    </section>
  </section>
}

async function fetchJSON(path, options) {
  const response = await fetch(path, options)
  const data = await response.json()
  if (!response.ok) throw new Error(data.error || 'Unable to complete the request.')
  return data
}

export default function App() {
  const [examples,setExamples]=useState([])
  const [selected,setSelected]=useState('')
  const [reference,setReference]=useState('')
  const [answer,setAnswer]=useState('')
  const [report,setReport]=useState(null)
  const [busy,setBusy]=useState(false)
  const [ready,setReady]=useState(false)
  const [error,setError]=useState('')
  const mounted=useRef(true)
  const edited=useRef(false)
  useScrollReveal()

  useEffect(()=>{
    mounted.current=true
    const controller=new AbortController()
    fetchJSON('/api/examples',{signal:controller.signal}).then(data=>{
      if (!mounted.current) return
      setReady(true);setExamples(data.examples)
      if (!edited.current && data.examples.length) {
        const i=data.examples.length-1, demo=data.examples[i]
        setSelected(String(i));setReference(demo.reference);setAnswer(demo.answer)
      }
    }).catch(err=>{if(err.name!=='AbortError'&&mounted.current){setReady(false);setError('Could not reach the local Python server. Run python app.py and reload.')}})
    return()=>{mounted.current=false;controller.abort()}
  },[])

  function change(type,value) {
    edited.current=true; setSelected('');setReport(null);setError('')
    if(type==='reference')setReference(value);else setAnswer(value)
  }
  function loadDemo(value) {
    edited.current=true
    setSelected(value)
    if(value!==''){
      const demo=examples[Number(value)]
      setReference(demo.reference);setAnswer(demo.answer);setReport(null);setError('')
    }
  }
  function clear() {
    edited.current=true;setReference('');setAnswer('');setSelected('');setReport(null);setError('')
  }
  async function analyze(event) {
    event?.preventDefault()
    if(busy || (!reference.trim()&&!answer.trim())) return
    setBusy(true);setReport(null);setError('')
    try {
      const data=await fetchJSON('/api/check',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({reference,answer})})
      setReport(data)
      // Wait for React to paint before scrolling to the report.
      setTimeout(()=>document.getElementById('results')?.scrollIntoView({behavior:'smooth',block:'start'}),80)
    } catch(err) { setError(err.message || 'Analysis failed. Please try again.') }
    finally { setBusy(false) }
  }
  const scrollToWorkspace = () => document.getElementById('workspace')?.scrollIntoView({behavior:'smooth'})
  const scrollToMethod = () => document.getElementById('method')?.scrollIntoView({behavior:'smooth'})
  const status = ready ? 'Local engine ready' : 'Connecting to engine'

  return <>
    <header className="topbar"><div className="nav-shell">
      <a className="brand" href="#" aria-label="Grounded or Not home"><Mark/><span>Grounded<span className="brand-accent"> or Not.</span><small>AI ANSWER CHECKER</small></span></a>
      <nav aria-label="Main navigation"><a href="#workspace">Workspace</a><button onClick={scrollToMethod}>How it works <Icon name="info" size={15}/></button></nav>
      <div className={`engine-status ${ready?'online':''}`}><span/>{status}</div>
    </div></header>
    <main className="page">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><span className="tiny-diamond"/> REFERENCE-BASED AI EVALUATION</div>
          <h1>Truth beyond<br/><em>the answer.</em></h1>
          <p>Trace AI-generated claims back to their source. Find unsupported facts, conflicting details, and what the answer leaves out.</p>
          <div className="hero-actions"><button className="primary-button" onClick={scrollToWorkspace}>Verify an answer <Icon name="arrow" size={18}/></button><button className="text-button" onClick={scrollToMethod}>Explore the method <Icon name="arrow" size={16}/></button></div>
          <div className="hero-meta"><span><Icon name="shield" size={16}/> Runs locally</span><span><Icon name="terminal" size={16}/> Deterministic Python</span></div>
        </div>
        <Orb analyzing={busy} report={report}/>
      </section>

      <section className="capabilities reveal" id="capabilities" aria-labelledby="capabilities-title">
        <div className="section-heading"><div><span className="eyebrow"><span className="tiny-diamond"/> WHAT IT CATCHES</span><h2 id="capabilities-title">Built to catch what matters.</h2></div></div>
        <div className="capability-grid">
          <article className="capability-card reveal-child" style={stagger(0)}><span className="capability-icon"><Icon name="alert" size={21}/></span><h3>Contradiction detection</h3><p>Flags claims that directly conflict with the reference &mdash; different numbers, dates, or negated facts &mdash; separately from claims that are merely unsupported.</p></article>
          <article className="capability-card reveal-child" style={stagger(1)}><span className="capability-icon"><Icon name="search" size={21}/></span><h3>Number &amp; date matching</h3><p>Normalizes percentages, counts, years and dates, then checks every figure in the answer against the source document.</p></article>
          <article className="capability-card reveal-child" style={stagger(2)}><span className="capability-icon"><Icon name="shield" size={21}/></span><h3>Entity verification</h3><p>Surfaces key named entities and terms missing from the best-matching reference sentence, so vague or invented specifics stand out.</p></article>
          <article className="capability-card reveal-child" style={stagger(3)}><span className="capability-icon"><Icon name="layers" size={21}/></span><h3>Missing fact detection</h3><p>Lists important reference sentences that never appear in the answer, revealing what the AI left out.</p></article>
          <article className="capability-card reveal-child" style={stagger(4)}><span className="capability-icon"><Icon name="info" size={21}/></span><h3>Transparent scoring</h3><p>Every verdict shows key-term coverage and Jaccard similarity so you can see exactly how close each match is.</p></article>
          <article className="capability-card reveal-child" style={stagger(5)}><span className="capability-icon"><Icon name="download" size={21}/></span><h3>Exportable reports</h3><p>Download the full claim-level audit as JSON for your records, reviews, or compliance workflows.</p></article>
        </div>
      </section>

      <section className="method reveal" id="method" aria-labelledby="method-title">
        <div className="section-heading"><div><span className="eyebrow"><span className="tiny-diamond"/> DETERMINISTIC CHECKER</span><h2 id="method-title">How it works.</h2></div></div>
        <ol className="method-steps">
          <li className="reveal-child" style={stagger(0)}><strong>Split and normalize</strong><p>Extract independent claims and standardize numbers, percentages, years and dates.</p></li>
          <li className="reveal-child" style={stagger(1)}><strong>Find the closest evidence</strong><p>Rank reference sentences using 70% content-word coverage and 30% Jaccard similarity.</p></li>
          <li className="reveal-child" style={stagger(2)}><strong>Compare the facts</strong><p>Verify numbers, dates, entity terms, explicit negation and antonyms. Flag contradictions separately.</p></li>
          <li className="reveal-child" style={stagger(3)}><strong>Explain the verdict</strong><p>Supported at 80% or higher coverage with matching facts; partial from 40%; unsupported for insufficient overlap or direct wording conflicts.</p></li>
        </ol>
        <div className="method-note"><Icon name="info" size={20}/><p>Rule-based, not semantic understanding. Paraphrases, pronouns and complex grammar may be misclassified. Treat the reference as the supplied ground truth.</p></div>
      </section>

      <section className="workspace" id="workspace" aria-labelledby="workspace-title">
        <div className="workspace-title"><div><h2 id="workspace-title">Verification workspace</h2><p>Provide the reference and AI answer, then compare their facts.</p></div><div className="workspace-actions"><div className="demo-select"><Icon name="spark" size={16}/><select aria-label="Load a demo" value={selected} onChange={e=>loadDemo(e.target.value)} disabled={busy||!examples.length}><option value="">Load a demo</option>{examples.map((demo,i)=><option value={i} key={i}>{demo.name} demo</option>)}</select><Icon name="down" size={14}/></div><button type="button" className="secondary-button reset-button" disabled={busy} onClick={clear}><Icon name="reset" size={16}/> Clear</button></div></div>
        <form onSubmit={analyze}>
          <div className="editors">
            <Editor title="Reference document" type="reference" value={reference} onChange={v=>change('reference',v)} placeholder="Paste the source document or upload a text file…" onError={setError} disabled={busy}/>
            <Editor title="AI-generated answer" type="answer" value={answer} onChange={v=>change('answer',v)} placeholder="Paste the AI answer to check…" onError={setError} disabled={busy}/>
          </div>
          {error&&<div className="error-banner" role="alert"><Icon name="alert"/> {error}</div>}
          <div className="analyze-bar"><div><Icon name="shield" size={19}/><span>Your documents stay in this local application.</span></div><button className="analyze-button" type="submit" disabled={busy||(!reference.trim()&&!answer.trim())||!ready}>{busy?<><span className="spinner"/> Comparing evidence…</>:<><Icon name="search" size={20}/> Analyze answer <Icon name="arrow" size={18}/></>}</button></div>
          <span className="sr-only" role="status">{busy?'Analyzing answer':report?'Analysis complete':''}</span>
        </form>
      </section>

      {report && <Results key={JSON.stringify(report.summary)} report={report}/>}

      <section className="about reveal" id="about" aria-labelledby="about-title">
        <div className="section-heading"><div><span className="eyebrow"><span className="tiny-diamond"/> ABOUT</span><h2 id="about-title">Built to verify, not to trust.</h2></div></div>
        <div className="about-grid">
          <div>
            <p>Grounded or Not checks AI-generated answers against a reference document you provide. It is deterministic &mdash; the same inputs always produce the same verdict, with no semantic guessing and no hidden model calls.</p>
            <p>Everything runs in your local application. Numbers, dates, named entities and negation are compared against the best-matching reference sentences, and every claim receives a plain-language verdict alongside the evidence it was matched to.</p>
            <p>No data is uploaded, no external model is consulted, and no results are stored anywhere but your own browser. The reference you paste is treated as ground truth.</p>
          </div>
          <div className="about-panel reveal-child" style={stagger(0)}>
            <h3><Icon name="shield" size={18}/> How it stays honest</h3>
            <ul>
              <li>Claims are split and normalized before any comparison.</li>
              <li>Reference sentences are ranked by coverage and similarity.</li>
              <li>Contradictions are flagged separately from unsupported claims.</li>
              <li>Missing reference facts are listed explicitly.</li>
            </ul>
          </div>
        </div>
      </section>

      <section className="faq reveal" id="faq" aria-labelledby="faq-title">
        <div className="section-heading"><div><span className="eyebrow"><span className="tiny-diamond"/> FREQUENTLY ASKED</span><h2 id="faq-title">Questions &amp; answers</h2></div></div>
        <div className="faq-grid">
          {FAQS.map((faq,i)=><details key={faq.q} className="faq-item reveal-child" style={stagger(i)}><summary><span>{faq.q}</span><Icon name="down" size={16}/></summary><p>{faq.a}</p></details>)}
        </div>
      </section>

    </main>
    <footer className="reveal"><div className="footer-shell"><span><Mark/> Grounded or Not</span><span>Reference grounding, not independent fact verification.</span><div className="footer-links reveal-child" style={stagger(1)}><a href="#about">About</a><a href="#faq">FAQ</a></div><button className="text-button" onClick={scrollToMethod}>Method & limitations <Icon name="arrow" size={15}/></button></div></footer>
  </>
}
