const $ = selector => document.querySelector(selector);
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const format = value => value == null ? '—' : Number(value).toLocaleString('vi-VN', {maximumFractionDigits:5});
const shortName = id => id.replace('data/raw/','');
const media = id => '/api/video?video_id=' + encodeURIComponent(id);
let catalogIds = [], last = null, visuals = null, previewURL = null, generation = 0;
const reasons = {insufficient_features:'Video chưa có đủ bằng chứng chuyển động để so sánh.', no_eligible_candidates:'Không có ứng viên đạt ngưỡng dữ liệu chung.', ok:'Đã xếp hạng xong.'};

async function api(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.detail || `Yêu cầu thất bại (${response.status})`);
  }
  return response.json();
}

function tab(id) {
  document.querySelectorAll('.tab-panel').forEach(panel => panel.hidden = panel.id !== id);
  document.querySelectorAll('[data-tab]').forEach(button => button.classList.toggle('active', button.dataset.tab === id));
}
document.querySelectorAll('[data-tab]').forEach(button => button.addEventListener('click', () => tab(button.dataset.tab)));

function preview() {
  $('#preview-note').hidden = true;
  const upload = $('input[name=source]:checked').value === 'upload';
  $('#catalog-fields').hidden = upload; $('#upload-fields').hidden = !upload;
  if (previewURL) { URL.revokeObjectURL(previewURL); previewURL = null; }
  if (upload) {
    const file = $('#file').files[0];
    if (file) { previewURL = URL.createObjectURL(file); $('#query-preview').src = previewURL; }
    else $('#query-preview').removeAttribute('src');
    $('#query-name').textContent = file ? file.name : 'Chưa chọn tệp';
  } else {
    if ($('#catalog').value) $('#query-preview').src = media($('#catalog').value);
    else $('#query-preview').removeAttribute('src');
    $('#query-name').textContent = shortName($('#catalog').value);
  }
}

$('#query-preview').addEventListener('error', () => {
  const upload = $('input[name=source]:checked').value === 'upload';
  if (upload && !$('#file').files[0]) return;
  $('#preview-note').textContent = upload
    ? 'Trình duyệt không phát được bản xem trước này. Bạn vẫn có thể tìm kiếm và xem ảnh giải mã trong tab Các bước trung gian.'
    : 'Chưa tải được video xem trước. Hãy thử chọn lại video hoặc kiểm tra kết nối tới máy chủ.';
  $('#preview-note').hidden = false;
});
$('#query-preview').addEventListener('loadeddata', () => { $('#preview-note').hidden = true; });
document.querySelectorAll('[name=source]').forEach(input => input.addEventListener('change', preview));
$('#file').addEventListener('change', preview); $('#catalog').addEventListener('change', preview);
$('#filter').addEventListener('input', () => {
  const filter = $('#filter').value.toLowerCase();
  const options = catalogIds.filter(id => id.toLowerCase().includes(filter));
  $('#catalog').replaceChildren(...options.map(id => new Option(shortName(id), id)));
  preview();
});

function render(data) {
  last = data; visuals = data.visuals || null;
  const trace = data.retrieval_trace || {};
  const strategy = 'HNSW + chấm lại A–F';
  $('#export').disabled = false; $('#load-steps').disabled = data.source !== 'stored_features';
  $('#metrics').innerHTML = `<div class="metric"><strong>${data.results.length} / 5</strong><span>video tìm được</span></div><div class="metric"><strong>${data.eligible_candidates}</strong><span>ứng viên đủ dữ liệu</span></div><div class="metric"><strong>${format(data.ranking_ms)} ms</strong><span>${strategy}</span></div><div class="metric"><strong>${trace.reranked_candidates ?? data.reranked_candidates ?? data.catalog_candidates}</strong><span>video chấm chính xác</span></div><div class="metric"><strong>${format(data.extraction_seconds)} s</strong><span>trích query${data.source === 'stored_features' ? ' (đã lưu)' : ''}</span></div>`;
  if (data.http_seconds != null) $('#metrics').insertAdjacentHTML('beforeend', `<div class="metric"><strong>${format(data.http_seconds)} s</strong><span>toàn bộ yêu cầu HTTP</span></div>`);
  const prep = data.preprocessing;
  const normalization = prep ? ` Đầu vào ${format(prep.source_duration_seconds)} s, ${format(prep.source_fps)} FPS → ${prep.processed_frame_count} frame ở 25 FPS, ${prep.processed_width}×${prep.processed_height}; xử lý toàn bộ video.` : '';
  $('#result-note').textContent = `Truy vấn: ${shortName(data.query)}. Điểm 0–1 chỉ xếp hạng độ gần trong kho, không xác nhận hành động hoặc phát hiện nội dung ngoài KTH. Support là tỷ lệ dữ liệu chung.${normalization}`;
  $('#results').innerHTML = data.results.map((row,index) => `<article class="card"><video controls preload="metadata" src="${media(row.video_id)}" aria-label="Kết quả ${index+1}"></video><div class="meta"><div class="meta-head"><span class="rank">TOP ${index+1}</span><strong>${row.similarity.toFixed(4)}</strong></div><p class="name">${esc(shortName(row.video_id))}</p><div class="bar"><i style="width:${row.similarity*100}%"></i></div><p class="score">Dữ liệu chung ${(row.support*100).toFixed(1)}% · ${row.groups.map(g=>g.toUpperCase()).join(' · ')}</p><button class="secondary" data-result="${index}">Giải thích điểm số</button></div></article>`).join('') || `<div class="empty"><h3>Chưa đủ dữ liệu để xếp hạng</h3><p>${esc(reasons[data.reason] || data.reason)}</p><p>Xem các bước trung gian để kiểm tra vùng người và quan sát hợp lệ.</p></div>`;
  document.querySelectorAll('[data-result]').forEach(button => button.addEventListener('click', () => {$('#compare').value=button.dataset.result; renderScore();tab('features-panel');}));
  $('#status').textContent = `${reasons[data.reason] || data.reason} ${data.reason !== 'insufficient_features' && data.results.length < 5 ? (data.shortfall_reason ? 'Hợp ứng viên HNSW có ít hơn 5 video đạt ngưỡng chất lượng.' : 'Không tự giảm ngưỡng để lấy đủ 5 kết quả.') : ''}`;
  $('#features').innerHTML = data.explanation.groups.map(g => `<details><summary>${esc(g.title)} <span class="hint">— ${g.valid_dimensions}/${g.dimension} chiều có phép đo</span></summary><p class="${g.usable ? 'hint' : 'warning'}">${g.usable ? 'Nhóm đủ điều kiện so sánh.' : 'Nhóm bị loại: chưa đủ quan sát, tỷ lệ hoặc số chiều hợp lệ.'}</p><p class="hint">${g.observations} quan sát · ${(g.observation_ratio*100).toFixed(1)}% · trọng số ${g.weight}. Chiều active chỉ được so sánh khi cả nhóm và phần giao với ứng viên đều đạt ngưỡng.</p><div class="table-wrap"><table><thead><tr><th>Chiều</th><th>Giá trị gốc</th><th>Hợp lệ</th><th>Mean kho</th><th>Std kho</th><th>z query</th></tr></thead><tbody>${g.fields.map(f=>`<tr><td>${esc(f.name)}</td><td>${format(f.value)}</td><td>${f.valid ? (f.active ? 'Có · chiều active' : 'Có · loại hằng/ít mẫu') : 'Thiếu'}</td><td>${format(f.mean)}</td><td>${format(f.scale)}</td><td>${format(f.z)}</td></tr>`).join('')}</tbody></table></div></details>`).join('');
  $('#compare').replaceChildren(...data.results.map((row,index)=>new Option(`#${index+1} · ${shortName(row.video_id)}`,index)));
  renderScore(); $('#visuals').innerHTML=''; $('#temporal').innerHTML=''; $('#visual-controls').hidden=true;
  const counts = Object.entries(trace.per_group_candidates || {}).map(([g, count]) => `${g.toUpperCase()}: ${count}`).join(', ');
  const candidateStep = data.reason === 'insufficient_features' ? 'Query không đủ nhóm đặc trưng để tìm kiếm.' : `HNSW lấy ${trace.candidate_union} ứng viên sau khi hợp ID (${counts}) trong ${format(trace.candidate_ms)} ms; công thức A–F chấm lại ${trace.reranked_candidates} video trong ${format(trace.rerank_ms)} ms. ef_search=${trace.ef_search}.`;
  $('#steps-status').textContent = candidateStep + ' ' + (data.source === 'stored_features' ? 'Bấm “Xem ảnh trung gian” để trích lại riêng cho minh họa và kiểm tra khớp dữ liệu kho.' : 'Ảnh lấy từ chính lần trích query vừa dùng để tìm kiếm.');
  if (visuals) renderVisuals();
}

function renderScore() {
  if (!last) return;
  const row = last.results[Number($('#compare').value)];
  if (!row) {$('#score-detail').textContent='Chưa có kết quả đủ điều kiện.';return;}
  $('#score-detail').innerHTML = `<p class="formula">${esc(last.explanation.formula)}</p><div class="table-wrap"><table><thead><tr><th>Nhóm</th><th>Khoảng cách d</th><th>Thang m</th><th>Điểm nhóm</th><th>Đóng góp vào S</th><th>Dữ liệu chung</th></tr></thead><tbody>${row.groups.map(g=>`<tr><td>${g.toUpperCase()}</td><td>${format(row.group_distances[g])}</td><td>${format(last.explanation.groups.find(x=>x.group===g).distance_scale)}</td><td>${format(row.group_similarities[g])}</td><td>${format(row.weighted_contributions[g])}</td><td>${(row.common_dimension_fraction[g]*100).toFixed(1)}%</td></tr>`).join('')}</tbody></table></div><p><strong>Tổng đóng góp = ${format(row.similarity)}</strong> · dữ liệu chung ${(row.support*100).toFixed(1)}% ≥ 70%.</p><p class="hint">Mẫu số Σw chỉ gồm các nhóm thực sự so sánh được. Nhóm thiếu không được cho điểm 0 để kéo sai khoảng cách.</p>`;
}
$('#compare').addEventListener('change',renderScore);

function renderVisuals() {
  $('#visual-controls').hidden = false;
  $('#frame-select').replaceChildren(...visuals.samples.map((s,i)=>new Option(`Frame ${s.frame} · ${s.seconds.toFixed(2)} giây${!s.motion_valid ? ' · chuyển động thiếu' : ''}`,i)));
  if (visuals.matches_stored_features === false) $('#steps-status').textContent = visuals.numerically_equivalent ? 'Cờ hợp lệ khớp; vector gần bằng trong sai số rtol=atol=10⁻⁶, không khớp tuyệt đối. Ảnh là lần trích lại trên môi trường hiện tại; vector và điểm trong kho không bị thay đổi.' : 'Cảnh báo: trích lại không khớp kho. Ảnh dưới đây là lần trích mới, không phải bằng chứng cho vector đã lưu.';
  else if (visuals.matches_stored_features) $('#steps-status').textContent = `Trích lại để minh họa: ${format(visuals.seconds)} s. Vector và cờ hợp lệ A–F khớp hoàn toàn dữ liệu kho.`;
  renderFrame(); renderTemporal();
}
function renderFrame() {
  if (!visuals) return;
  const s = visuals.samples[Number($('#frame-select').value)];
  const stages = [['gray','1. Ảnh xám','Pixel đầu vào theo thứ tự frame.'],['mask','2. Mặt nạ người',s.region_valid?'Trắng: pixel thuộc vùng người.':'Thiếu vùng người ở frame này.'],['region','3. Hộp bao','Xanh: mặt nạ; vàng: hộp đo.'],['motion','4. Chuyển động B',s.motion_valid?'Lưới 6×2, mũi tên trung bình phóng đại 4×.':'Không đủ tham chiếu chuyển động.'],['person32','5. Chuẩn hóa E',s.person32_valid?'Vùng người 32×32 pixel.':'Không có vùng chuẩn hóa hợp lệ.'],['difference','6. Sai khác F',s.difference_valid?'Đỏ: |I(t+1)−I(t)| > 12 trong lưới 4×4.':'Thiếu quan sát F ở cặp này.']];
  $('#visuals').innerHTML=stages.map(([key,title,note])=>`<figure><img src="${s[key]}" alt="${esc(title)} tại frame ${s.frame}"><figcaption><strong>${title}</strong><span>${note}</span></figcaption></figure>`).join('');
}
$('#frame-select').addEventListener('change',renderFrame);
function renderTemporal() {
  const values=visuals.temporal.activity || []; if(!values.length)return;
  const colors=['#24543b','#889a32','#197d8b','#ae7656','#7878b5','#9c517a'];
  const max=Math.max(1e-9,...values.flat().filter(v=>v!==null));
  const paths=colors.map((color,row)=>{let path='',open=false;values.forEach((v,t)=>{if(v[row]===null){open=false;return;}path+=`${open?'L':'M'}${(35+t/Math.max(1,values.length-1)*625).toFixed(2)},${(155-v[row]/max*130).toFixed(2)} `;open=true;});return `<path d="${path}" stroke="${color}" stroke-width="1.5" fill="none"/>`;}).join('');
  $('#temporal').innerHTML=`<h3>Nhóm D · Hoạt động theo thời gian</h3><p class="hint">Trục ngang: vị trí cặp frame (0–${values.length-1}); trục dọc: mức flow tương đối (0–${format(max)}). Đường đứt là thiếu quan sát; không nối qua đoạn thiếu.</p><svg class="chart" viewBox="0 0 680 180" role="img" aria-label="Sáu chuỗi hoạt động theo hàng của cơ thể"><path d="M35 20V155H665" stroke="#becdb3" fill="none"/>${paths}</svg><div class="legend">${colors.map((c,i)=>`<span style="color:${c}">● Hàng ${i+1}: đoạn liên tục [${visuals.temporal.longest_start[i]}, ${visuals.temporal.longest_stop[i]})</span>`).join('')}</div>`;
}

$('#load-steps').addEventListener('click',async()=>{
  if(!last)return; const current=generation, key=last.query;
  $('#load-steps').disabled=true;$('#steps-status').textContent='Đang trích lại ảnh trung gian và đối chiếu vector…';
  try{const data=await api('/api/explain/catalog?video_id='+encodeURIComponent(key));if(current!==generation)return;visuals=data;last.visuals=data;renderVisuals();}
  catch(error){if(current===generation)$('#steps-status').textContent=error.message;}
  finally{if(current===generation)$('#load-steps').disabled=false;}
});
$('#search').addEventListener('click',async()=>{
  const upload=$('input[name=source]:checked').value==='upload', file=$('#file').files[0];
  if(upload && !file){$('#status').textContent='Hãy chọn một tệp MP4 trước.';return;}
  if(!upload && !$('#catalog').value){$('#status').textContent='Không có video khớp bộ lọc.';return;}
  if(upload && file.size>128*1024*1024){$('#status').textContent='Tệp vượt quá 128 MiB.';return;}
  generation++;$('#search').disabled=true;$('#load-steps').disabled=true;$('#export').disabled=true;
  $('#status').textContent=upload?'Đang tải, trích A–F và tạo ảnh trung gian…':'Đang so sánh đặc trưng với kho…';
  tab('results-panel');
  try{const started=performance.now();const data=upload?await api('/api/search/upload?filename='+encodeURIComponent(file.name),{method:'POST',headers:{'Content-Type':'video/mp4'},body:file}):await api('/api/search/catalog?video_id='+encodeURIComponent($('#catalog').value));data.http_seconds=(performance.now()-started)/1000;render(data);}
  catch(error){$('#status').textContent='Lỗi: '+error.message;$('#result-note').textContent='Tìm kiếm mới thất bại. Kết quả còn hiển thị (nếu có) thuộc truy vấn trước.';}
  finally{$('#search').disabled=false;}
});
$('#export').addEventListener('click',()=>{if(!last)return;const url=URL.createObjectURL(new Blob([JSON.stringify(last,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='cbvr-search-report.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
api('/api/videos').then(data=>{catalogIds=data.videos;$('#catalog').replaceChildren(...catalogIds.map(id=>new Option(shortName(id),id)));$('#health').textContent=`PostgreSQL · ${data.count} video`;$('#status').textContent='Chọn video và bắt đầu tìm kiếm.';$('#search').disabled=false;preview();}).catch(error=>{$('#status').textContent=error.message;$('#health').textContent='Kho chưa sẵn sàng';});
