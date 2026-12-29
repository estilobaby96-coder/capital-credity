/**
 * Módulo compartilhado para Upload em chunks, Player (streaming Range) e Download
 * de vídeos de confirmação de empréstimo.
 */
(function () {
    const VIDEO_CHUNK_SIZE = 1536 * 1024; // 1.5 MB por chunk (seguro para limite de 4.5 MB da Vercel)
    const brlFormatter = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });

    function formatBytes(bytes) {
        if (!bytes) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return `${(bytes / Math.pow(k, i)).toFixed(1)} ${sizes[i]}`;
    }

    function getAuthToken() {
        return localStorage.getItem('token') || '';
    }

    async function enviarArquivoVideoEmChunks(emprestimoId, file, onProgress) {
        const totalChunks = Math.ceil(file.size / VIDEO_CHUNK_SIZE);
        const token = getAuthToken();

        const initRes = await fetch(`/emprestimos/${emprestimoId}/video/init`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`,
            },
            body: JSON.stringify({
                filename: file.name || `video_emprestimo_${emprestimoId}.mp4`,
                content_type: file.type || 'video/mp4',
                total_size: file.size,
                total_chunks: totalChunks,
            }),
        });

        if (initRes.status === 401) {
            logout();
            throw new Error('Sessão expirada');
        }
        if (!initRes.ok) {
            const err = await initRes.json().catch(() => ({}));
            throw new Error(err.detail || 'Erro ao iniciar envio do vídeo.');
        }

        const { video_id } = await initRes.json();

        for (let i = 0; i < totalChunks; i++) {
            const start = i * VIDEO_CHUNK_SIZE;
            const end = Math.min(file.size, start + VIDEO_CHUNK_SIZE);
            const slice = file.slice(start, end);

            const chunkRes = await fetch(
                `/emprestimos/${emprestimoId}/video/chunk?video_id=${video_id}&chunk_index=${i}`,
                {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/octet-stream',
                        'Authorization': `Bearer ${token}`,
                    },
                    body: slice,
                }
            );

            if (!chunkRes.ok) {
                const err = await chunkRes.json().catch(() => ({}));
                throw new Error(err.detail || `Erro ao enviar parte ${i + 1} do vídeo.`);
            }

            if (typeof onProgress === 'function') {
                const pct = Math.round(((i + 1) / totalChunks) * 100);
                onProgress(pct, i + 1, totalChunks);
            }
        }
    }

    async function abrirUploadVideo(emprestimoId, numContrato, clienteNome, valorTotal, onSuccess) {
        const valorFormatado = valorTotal ? brlFormatter.format(valorTotal) : '-';
        const result = await Swal.fire({
            title: 'Enviar Vídeo do Cliente',
            html: `
                <div class="text-left text-sm space-y-3">
                    <div class="p-3 rounded bg-gray-100 dark:bg-gray-800">
                        <p><strong>Contrato:</strong> ${numContrato || '#' + emprestimoId}</p>
                        <p><strong>Cliente:</strong> ${clienteNome || '-'}</p>
                        <p><strong>Valor Total:</strong> ${valorFormatado}</p>
                    </div>
                    <label class="flex flex-col items-center justify-center w-full h-32 border-2 border-dashed border-gray-400 rounded-lg cursor-pointer hover:bg-gray-100 dark:hover:bg-gray-800 transition">
                        <i class="fa-solid fa-video text-3xl text-green-500 mb-2"></i>
                        <span class="font-semibold text-green-600 dark:text-green-400">Clique para escolher o vídeo</span>
                        <span id="swalVideoFileName" class="text-xs text-gray-500 mt-1 px-2 text-center">MP4, MOV, WebM...</span>
                        <input id="swalVideoInput" type="file" accept="video/*" class="hidden" onchange="
                            const f = this.files[0];
                            document.getElementById('swalVideoFileName').innerText = f ? f.name + ' (' + (f.size / 1048576).toFixed(1) + ' MB)' : 'MP4, MOV, WebM...';
                        " />
                    </label>
                    <div id="swalUploadProgressWrap" class="hidden">
                        <div class="w-full bg-gray-300 dark:bg-gray-700 rounded-full h-3 overflow-hidden">
                            <div id="swalUploadProgressBar" class="bg-green-500 h-3 transition-all" style="width: 0%"></div>
                        </div>
                        <p id="swalUploadProgressText" class="text-xs text-center mt-1 text-gray-500">Enviando... 0%</p>
                    </div>
                </div>
            `,
            showCancelButton: true,
            confirmButtonText: 'Salvar no Banco',
            cancelButtonText: 'Cancelar',
            confirmButtonColor: '#00C853',
            preConfirm: async () => {
                const input = document.getElementById('swalVideoInput');
                const file = input && input.files ? input.files[0] : null;
                if (!file) {
                    Swal.showValidationMessage('Selecione um arquivo de vídeo primeiro.');
                    return false;
                }
                const wrap = document.getElementById('swalUploadProgressWrap');
                const bar = document.getElementById('swalUploadProgressBar');
                const txt = document.getElementById('swalUploadProgressText');
                wrap.classList.remove('hidden');

                try {
                    await enviarArquivoVideoEmChunks(emprestimoId, file, (pct) => {
                        bar.style.width = `${pct}%`;
                        txt.innerText = `Enviando para o banco... ${pct}%`;
                    });
                    return true;
                } catch (err) {
                    Swal.showValidationMessage(err.message || 'Falha ao enviar vídeo.');
                    return false;
                }
            },
            allowOutsideClick: () => !Swal.isLoading(),
        });

        if (result.isConfirmed) {
            await Swal.fire('Sucesso!', 'Vídeo salvo com segurança no banco de dados.', 'success');
            if (typeof onSuccess === 'function') onSuccess();
        }
    }

    async function baixarVideoEmprestimo(emprestimoId) {
        const token = getAuthToken();
        const btn = document.getElementById('btnDownloadVideoModal');
        const statusEl = document.getElementById('videoDownloadStatus');
        if (btn) btn.disabled = true;
        if (statusEl) {
            statusEl.classList.remove('hidden');
            statusEl.innerText = 'Preparando download...';
        }

        try {
            const infoRes = await fetch(`/emprestimos/${emprestimoId}/video/info`, {
                headers: { 'Authorization': `Bearer ${token}` },
            });
            if (!infoRes.ok) throw new Error('Não foi possível obter informações do vídeo.');
            const info = await infoRes.json();

            const parts = [];
            for (let i = 0; i < info.total_chunks; i++) {
                const res = await fetch(`/emprestimos/${emprestimoId}/video/chunk/${i}`, {
                    headers: { 'Authorization': `Bearer ${token}` },
                });
                if (!res.ok) throw new Error(`Erro ao baixar parte ${i + 1} do vídeo.`);
                const buf = await res.arrayBuffer();
                parts.push(buf);
                if (statusEl) {
                    const pct = Math.round(((i + 1) / info.total_chunks) * 100);
                    statusEl.innerText = `Baixando vídeo... ${pct}%`;
                }
            }

            const blob = new Blob(parts, { type: info.content_type || 'video/mp4' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = info.filename || `video_emprestimo_${emprestimoId}.mp4`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(() => URL.revokeObjectURL(url), 5000);

            if (statusEl) statusEl.innerText = 'Download concluído!';
        } catch (err) {
            Swal.fire('Erro', err.message || 'Erro ao baixar vídeo.', 'error');
        } finally {
            if (btn) btn.disabled = false;
        }
    }

    async function removerVideoEmprestimo(emprestimoId, onUpdated) {
        const confirm = await Swal.fire({
            title: 'Excluir Vídeo?',
            text: 'O vídeo será removido permanentemente do banco de dados.',
            icon: 'warning',
            showCancelButton: true,
            confirmButtonColor: '#d33',
            cancelButtonColor: '#6b7280',
            confirmButtonText: 'Sim, excluir',
            cancelButtonText: 'Cancelar',
        });

        if (!confirm.isConfirmed) return;

        try {
            await fetchAPI(`/emprestimos/${emprestimoId}/video`, { method: 'DELETE' });
            await Swal.fire('Excluído', 'Vídeo removido com sucesso.', 'success');
            if (typeof onUpdated === 'function') onUpdated();
        } catch (err) {
            Swal.fire('Erro', err.message || 'Erro ao remover vídeo.', 'error');
        }
    }

    async function abrirPlayerVideo(emprestimoId, numContrato, clienteNome, valorTotal, onUpdated) {
        const token = getAuthToken();
        const streamUrl = `/emprestimos/${emprestimoId}/video/stream?token=${encodeURIComponent(token)}&t=${Date.now()}`;
        const valorFormatado = valorTotal ? brlFormatter.format(valorTotal) : '-';

        let infoText = '';
        try {
            const info = await fetchAPI(`/emprestimos/${emprestimoId}/video/info`, { noCache: true });
            infoText = `${info.filename} • ${formatBytes(info.total_size)}`;
        } catch (e) {
            infoText = '';
        }

        await Swal.fire({
            title: `🎬 Vídeo — Contrato ${numContrato || '#' + emprestimoId}`,
            width: '720px',
            html: `
                <div class="text-left text-sm space-y-3">
                    <div class="flex flex-wrap justify-between gap-2 text-xs text-gray-500 dark:text-gray-400">
                        <span><strong>Cliente:</strong> ${clienteNome || '-'}</span>
                        <span><strong>Valor Total:</strong> ${valorFormatado}</span>
                    </div>
                    ${infoText ? `<p class="text-xs text-gray-400">${infoText}</p>` : ''}
                    <div class="w-full bg-black rounded-lg overflow-hidden">
                        <video controls playsinline preload="metadata" class="w-full max-h-[55vh] mx-auto">
                            <source src="${streamUrl}">
                            Seu navegador não suporta reprodução de vídeo.
                        </video>
                    </div>
                    <p id="videoDownloadStatus" class="hidden text-xs text-center text-blue-500 font-semibold"></p>
                    <div class="flex flex-wrap justify-center gap-2 pt-2">
                        <button id="btnDownloadVideoModal" type="button" onclick="baixarVideoEmprestimo(${emprestimoId})" class="bg-blue-600 hover:bg-blue-700 text-white font-bold px-4 py-2 rounded shadow text-sm flex items-center gap-2">
                            <i class="fa-solid fa-download"></i> Baixar Vídeo
                        </button>
                        <button type="button" onclick="Swal.close(); abrirUploadVideo(${emprestimoId}, '${(numContrato || '').replace(/'/g, "\\'")}', '${(clienteNome || '').replace(/'/g, "\\'")}', ${valorTotal || 0}, window.__videoOnUpdated)" class="bg-yellow-500 hover:bg-yellow-600 text-white font-bold px-4 py-2 rounded shadow text-sm flex items-center gap-2">
                            <i class="fa-solid fa-rotate"></i> Trocar Vídeo
                        </button>
                        <button type="button" onclick="removerVideoEmprestimo(${emprestimoId}, window.__videoOnUpdated)" class="bg-red-600 hover:bg-red-700 text-white font-bold px-4 py-2 rounded shadow text-sm flex items-center gap-2">
                            <i class="fa-solid fa-trash"></i> Excluir
                        </button>
                    </div>
                </div>
            `,
            showConfirmButton: false,
            showCloseButton: true,
            didOpen: () => {
                window.__videoOnUpdated = onUpdated;
            },
        });
    }

    async function abrirVideosCliente(clienteId, clienteNome, onUpdated) {
        try {
            const loans = await fetchAPI(`/clientes/${clienteId}/videos`, { noCache: true });
            if (!loans || loans.length === 0) {
                Swal.fire('Aviso', 'Este cliente ainda não possui empréstimos cadastrados.', 'info');
                return;
            }

            window.__videoOnUpdated = () => {
                if (typeof onUpdated === 'function') onUpdated();
            };

            const rowsHtml = loans.map(l => {
                const valorFmt = brlFormatter.format(l.valor_total || 0);
                const dataFmt = l.data_emprestimo ? new Date(l.data_emprestimo).toLocaleDateString('pt-BR') : '-';
                const nomeEsc = (clienteNome || '').replace(/'/g, "\\'");
                const contratoEsc = (l.numero_contrato || '#' + l.emprestimo_id).replace(/'/g, "\\'");
                const actionBtn = l.tem_video
                    ? `<button onclick="abrirPlayerVideo(${l.emprestimo_id}, '${contratoEsc}', '${nomeEsc}', ${l.valor_total || 0}, window.__videoOnUpdated)" class="bg-green-600 hover:bg-green-500 text-white text-xs font-bold px-3 py-1.5 rounded inline-flex items-center gap-1"><i class="fa-solid fa-video"></i> Assistir / Baixar</button>`
                    : `<button onclick="abrirUploadVideo(${l.emprestimo_id}, '${contratoEsc}', '${nomeEsc}', ${l.valor_total || 0}, window.__videoOnUpdated)" class="bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold px-3 py-1.5 rounded inline-flex items-center gap-1"><i class="fa-solid fa-cloud-arrow-up"></i> Enviar Vídeo</button>`;

                return `
                    <div class="p-3 rounded border border-gray-200 dark:border-gray-700 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-left">
                        <div>
                            <div class="font-bold text-sm">Contrato ${l.numero_contrato || '#' + l.emprestimo_id} <span class="text-xs font-normal text-gray-500">(${l.status})</span></div>
                            <div class="text-xs text-gray-500 dark:text-gray-400">Data: ${dataFmt} • Valor Total: <strong>${valorFmt}</strong></div>
                        </div>
                        <div>${actionBtn}</div>
                    </div>
                `;
            }).join('');

            await Swal.fire({
                title: `🎬 Vídeos — ${clienteNome}`,
                width: '640px',
                html: `<div class="space-y-2 max-h-[60vh] overflow-y-auto">${rowsHtml}</div>`,
                showConfirmButton: false,
                showCloseButton: true,
            });
        } catch (err) {
            Swal.fire('Erro', err.message || 'Erro ao carregar vídeos do cliente.', 'error');
        }
    }

    window.enviarArquivoVideoEmChunks = enviarArquivoVideoEmChunks;
    window.abrirUploadVideo = abrirUploadVideo;
    window.abrirPlayerVideo = abrirPlayerVideo;
    window.baixarVideoEmprestimo = baixarVideoEmprestimo;
    window.removerVideoEmprestimo = removerVideoEmprestimo;
    window.abrirVideosCliente = abrirVideosCliente;
})();

