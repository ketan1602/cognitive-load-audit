// Demo page — Run Comparison form handler
document.addEventListener('DOMContentLoaded', () => {
  const form = document.getElementById('demo-form');
  if (!form) return;

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(form);

    const payload = {
      application_id: fd.get('application_id'),
      applicant_name: fd.get('applicant_name'),
      applicant_age: parseInt(fd.get('applicant_age'), 10),
      policy_type: fd.get('policy_type'),
      coverage_amount_usd: parseFloat(fd.get('coverage_amount_usd')),
      annual_premium_estimate_usd: parseFloat(fd.get('annual_premium_estimate_usd')),
      credit_score: parseInt(fd.get('credit_score'), 10),
      claims_history_count: parseInt(fd.get('claims_history_count'), 10),
      risk_factors: fd.get('risk_factors').split(',').map(s => s.trim()).filter(Boolean),
      context_notes: fd.get('context_notes') || '',
    };

    document.getElementById('results').classList.remove('hidden');
    document.getElementById('results').classList.add('grid');
    document.getElementById('result-a').innerHTML = '<span class="text-[#f59e0b]">Running Path A...</span>';
    document.getElementById('result-b').innerHTML = '<span class="text-[#f59e0b]">Running Path B...</span>';

    try {
      const resp = await fetch('/api/demo/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await resp.json();
      renderResult('result-a', data.path_a);
      renderResult('result-b', data.path_b);
    } catch (err) {
      document.getElementById('result-a').textContent = 'Error: ' + err.message;
      document.getElementById('result-b').textContent = 'Error: ' + err.message;
    }
  });
});

function renderResult(id, r) {
  const el = document.getElementById(id);
  if (!r.success) {
    el.innerHTML = `<span class="text-[#ef4444] font-semibold">Failed</span><br/><span class="text-[#6b7280]">${r.error || 'unknown error'}</span>`;
    return;
  }
  const out = r.output || {};
  el.innerHTML = `
    <div class="space-y-2 text-[#e2e8f0]">
      <div><span class="text-[#6b7280]">Decision:</span> <span class="font-semibold">${out.decision || '—'}</span></div>
      <div><span class="text-[#6b7280]">Risk Tier:</span> ${out.risk_tier || '—'}</div>
      <div><span class="text-[#6b7280]">Premium:</span> $${(out.adjusted_premium_usd || 0).toFixed(2)}</div>
      <div><span class="text-[#6b7280]">Human Review:</span> ${out.requires_human_review ? 'Yes' : 'No'}</div>
      <div class="pt-2 border-t border-[#2a2d3a]">
        <div><span class="text-[#6b7280]">Duration:</span> ${r.duration_ms}ms</div>
        <div><span class="text-[#6b7280]">Cost:</span> $${(r.cost_usd || 0).toFixed(4)}</div>
        <div><span class="text-[#6b7280]">Audit Events:</span> ${r.audit_events}</div>
        <div><span class="text-[#6b7280]">Lifecycle States:</span> ${r.lifecycle_states ?? 'not tracked'}</div>
      </div>
    </div>
  `;
}
