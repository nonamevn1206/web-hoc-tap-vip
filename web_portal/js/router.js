/* ==========================================================================
   OmniEnglish AI V14 — Strictly Separated 14-Route Module Router (+ Admin)
   - Zero DOM overlap: only ONE .ws-panel carries .ws-active at any instant.
   - Auto-cleanup: stops podcast, music, YouTube video, exam timers & WS on switch.
   - Strict Role Guard: #nav-admin-btn & ws-admin exist ONLY for role === 'admin'.
   ========================================================================== */
(function () {
  'use strict';

  const ROUTE_TO_PANEL = {
    dashboard: 'ws-overview',
    k12: 'ws-k12',
    'ai-clinic': 'ws-ai-clinic',
    youtube: 'ws-youtube',
    ipa: 'ws-ipa',
    music: 'ws-music',
    exams: 'ws-exams',
    'study-guides': 'ws-study-guides',
    stories: 'ws-stories',
    podcasts: 'ws-podcasts',
    vocab: 'ws-vocab',
    games: 'ws-games',
    battle: 'ws-battle',
    classroom: 'ws-classroom',
    pricing: 'ws-pricing',
    'writing-academy': 'ws-writing-academy',
    knowledge: 'ws-knowledge',
    admin: 'ws-admin',
  };

  function normalizeRoute(view, subArg = null) {
    const raw = String(view || 'dashboard').trim().toLowerCase();
    if (['dashboard', 'home', 'overview', 'roadmap'].includes(raw)) {
      return { route: 'dashboard', subArg: raw === 'roadmap' ? 'roadmap' : subArg };
    }
    if (raw === 'preschool' || raw === 'kids') return { route: 'k12', subArg: 'preschool' };
    if (raw === 'k12') return { route: 'k12', subArg };
    if (raw === 'ai-clinic' || raw === 'ai-upgrade') return { route: 'ai-clinic', subArg };
    if (raw === 'youtube' || raw === 'video') return { route: 'youtube', subArg };
    if (raw === 'ipa' || raw === 'phonics') return { route: 'ipa', subArg };
    if (raw === 'music' || raw === 'songs' || raw === 'karaoke') return { route: 'music', subArg };
    if (['exams', 'ielts', 'toeic', 'aptis', 'cambridge', 'school'].includes(raw)) {
      return { route: 'exams', subArg: ['ielts', 'toeic', 'aptis', 'cambridge', 'school'].includes(raw) ? raw.toUpperCase() : subArg };
    }
    if (['writing-academy', 'writing', 'transformations', 'sentence-transformation'].includes(raw)) {
      return { route: 'writing-academy', subArg: ['transformations', 'sentence-transformation'].includes(raw) ? 'transformations' : subArg };
    }
    if (['knowledge', 'esp'].includes(raw)) return { route: 'knowledge', subArg };
    if (['study-guides', 'guides', 'grammar', 'tracks'].includes(raw)) {
      return { route: 'study-guides', subArg: ['grammar', 'tracks'].includes(raw) ? raw : subArg };
    }
    if (raw === 'stories' || raw === 'immersion') return { route: 'stories', subArg };
    if (raw === 'podcasts' || raw === 'podcast') return { route: 'podcasts', subArg };
    if (raw === 'vocab' || raw === 'vocabulary' || raw === 'srs') return { route: 'vocab', subArg };
    if (['games', 'game', 'game-world', 'arcade', 'play'].includes(raw)) return { route: 'games', subArg: subArg || 'world' };
    if (raw === 'battle' || raw === 'arena' || raw === '1v1') return { route: 'battle', subArg };
    if (['classroom', 'social', 'lms', 'analytics'].includes(raw)) {
      return { route: 'classroom', subArg: raw === 'analytics' ? 'analytics' : subArg };
    }
    if (raw === 'pricing' || raw === 'membership' || raw === 'plans') return { route: window.MONETIZATION_ENABLED ? 'pricing' : 'dashboard', subArg };
    if (raw === 'admin') return { route: 'admin', subArg };
    return { route: 'dashboard', subArg };
  }

  function isAdminUser() {
    const u = window.OmniVault?.getAuthUser?.();
    return Boolean(u && String(u.role || '').toLowerCase() === 'admin');
  }

  function syncAdminNavVisibility() {
    const navBtn = document.getElementById('nav-admin-btn');
    const secAdmin = document.getElementById('ws-admin');
    const admin = isAdminUser();
    if (navBtn) navBtn.classList.toggle('hidden', !admin);
    if (!admin && secAdmin) {
      secAdmin.classList.remove('ws-active');
      secAdmin.innerHTML = '';
      if (window.OmniState?.activeView === 'admin') {
        go('dashboard');
      }
    }
    syncSidebarActivePill();
  }

  function syncSidebarActivePill() {
    const nav = document.getElementById('sidebar-nav');
    const pill = document.getElementById('sidebar-active-pill');
    if (!nav || !pill) return;
    const act = nav.querySelector('.nav-item.active');
    if (!act || act.classList.contains('hidden')) {
      pill.style.opacity = '0';
      return;
    }
    pill.style.opacity = '1';
    pill.style.height = `${act.offsetHeight}px`;
    pill.style.transform = `translateY(${act.offsetTop}px)`;
  }

  function stopAllInactiveMedia(nextRoute) {
    if (nextRoute !== 'podcasts' && nextRoute !== 'stories') {
      window.OmniImmersion?.stopPodcastPlayback?.();
    }
    if (nextRoute !== 'music') {
      window.OmniMusic?.stopPlayback?.();
      window.OmniMascot?.setMusicBeat?.(false);
    }
    if (nextRoute !== 'youtube') {
      window.OmniYouTube?.leaveStudio?.();
    }
    if (nextRoute !== 'exams') {
      window.OmniExams?.cleanupExamTimers?.();
      if (!window.OmniExams?.hasActiveLockedSession?.()) {
        window.isExamLocked = false;
      }
    }
    if (nextRoute !== 'battle' && nextRoute !== 'classroom') {
      window.OmniSocialLMS?.cleanupSocialSockets?.();
    }
    if (nextRoute !== 'games' && nextRoute !== 'battle') {
      window.OmniGames?.cleanup?.();
      window.OmniGameWorld?.cleanup?.();
    }
  }

  async function go(view, subArg = null) {
    let { route, subArg: resolvedArg } = normalizeRoute(view, subArg);

    if (!window.OmniExams?.hasActiveLockedSession?.()) {
      window.isExamLocked = false;
    }
    const isLocked = Boolean(window.isExamLocked || window.OmniExams?.hasActiveLockedSession?.());
    if (isLocked && route !== 'exams') {
      window.OmniUI?.toast?.('🔒 Đang trong phòng thi! Chỉ có thể Kết thúc thi hoặc tải lại ứng dụng.', 'warning');
      return;
    }

    if (route === 'admin' && !isAdminUser()) {
      window.OmniUI?.toast?.('Chỉ Quản trị viên (Admin) mới có quyền truy cập khu vực này.', 'warning');
      route = 'dashboard';
    }

    stopAllInactiveMedia(route);

    const panelId = ROUTE_TO_PANEL[route] || 'ws-overview';
    window.OmniState = window.OmniState || {};
    window.OmniState.activeView = route;
    localStorage.setItem('omni_active_view', route);

    document.querySelectorAll('.ws-panel').forEach((sec) => {
      const isMatch = sec.id === panelId;
      sec.classList.toggle('ws-active', isMatch);
      sec.classList.toggle('hidden', !isMatch);
    });

    const ROUTE_LABELS = {
      dashboard: 'Trang chủ Studio',
      k12: resolvedArg === 'preschool' ? 'Thế giới Mầm non' : 'K12 Academy (1–12)',
      'ai-clinic': 'Gia sư AI Tutor',
      youtube: 'Video Studio',
      ipa: 'Phòng Phát âm IPA',
      music: 'Music & Karaoke Studio',
      exams: resolvedArg ? `Khảo thí · ${String(resolvedArg)}` : 'Trung tâm Khảo thí',
      'study-guides': 'Đề cương & Tài liệu',
      stories: 'Thư viện Truyện Tranh',
      podcasts: 'Podcast Studio',
      vocab: 'Từ vựng & Ngữ pháp',
      games: 'Zopalish Game World',
      battle: 'Đấu trường Arena 1v1',
      classroom: 'Sổ tay, Lớp & Thành tích',
      'writing-academy': 'Writing Academy',
      knowledge: 'Knowledge & ESP',
      admin: 'Quản trị Admin',
    };
    const crumb = document.getElementById('topbar-crumb');
    if (crumb) crumb.textContent = ROUTE_LABELS[route] || 'Zopalish Studio';

    const activeNavKey = (route === 'exams' && ['IELTS', 'TOEIC', 'APTIS', 'CAMBRIDGE'].includes(String(resolvedArg || '').toUpperCase()))
      ? String(resolvedArg).toLowerCase()
      : (route === 'k12' && resolvedArg === 'preschool' ? 'preschool' : (route === 'dashboard' && resolvedArg === 'roadmap' ? 'roadmap' : route));
    document.querySelectorAll('.nav-item').forEach((btn) => {
      const isAct = btn.dataset.view === activeNavKey;
      btn.classList.toggle('active', isAct);
      if (isAct) {
        btn.closest('.v47-nav-group')?.classList.remove('is-collapsed');
      }
    });
    syncAdminNavVisibility();
    syncSidebarActivePill();

    // Update mobile bottom tabs state
    document.querySelectorAll('.mobile-tab-btn').forEach((btn) => {
      const t = btn.dataset.mobtab;
      let act = false;
      if (t === 'home' && route === 'dashboard') act = true;
      else if (t === 'video' && (route === 'youtube' || route === 'ipa')) act = true;
      else if (t === 'exam' && route === 'exams') act = true;
      else if (t === 'learn' && ['k12', 'ai-clinic', 'music', 'study-guides', 'stories', 'podcasts', 'vocab', 'games'].includes(route)) act = true;
      else if (t === 'me' && ['battle', 'classroom', 'pricing', 'admin'].includes(route)) act = true;
      btn.classList.toggle('active', act);
    });

    document.getElementById('sidebar')?.classList.remove('mobile-open');
    document.getElementById('sidebar-backdrop')?.classList.add('hidden');
    const mobSheet = document.getElementById('mobile-sheet-modal');
    if (mobSheet) { mobSheet.classList.add('hidden'); mobSheet.classList.remove('flex'); }

    window.scrollTo({ top: 0, behavior: 'instant' in window ? 'instant' : 'auto' });
    window.OmniSocialLMS?.pingPresence?.(route);

    try {
      if (route === 'dashboard') {
        await window.OmniEditorial?.hydrateHubDashboard?.();
        if (resolvedArg === 'roadmap') {
          document.getElementById('cefr-roadmap-hub')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      } else if (route === 'k12') {
        await window.OmniModulesV12?.renderK12View?.(resolvedArg);
      } else if (route === 'ai-clinic') {
        // AI clinic form lives directly inside #ws-ai-clinic
      } else if (route === 'youtube') {
        await window.OmniYouTube?.renderYouTubeStudio?.();
      } else if (route === 'ipa') {
        await window.OmniIpaLab?.renderIpaLab?.();
      } else if (route === 'music') {
        await window.OmniMusic?.renderMusicStudio?.();
      } else if (route === 'exams') {
        if (window.OmniExams?.hasActiveLockedSession?.()) {
          await window.OmniExams.resumeLockedSession();
        } else {
          await window.OmniExams?.renderExamsLobby?.(resolvedArg || null);
        }
      } else if (route === 'study-guides') {
        await window.OmniModulesV12?.renderStudyGuidesView?.(resolvedArg || null);
      } else if (route === 'stories') {
        await window.OmniImmersion?.renderStoriesOnly?.();
      } else if (route === 'podcasts') {
        await window.OmniImmersion?.renderPodcastsOnly?.();
      } else if (route === 'vocab') {
        await window.OmniVocab?.renderVocabView?.();
      } else if (route === 'games') {
        if (window.OmniGameWorld?.renderGameWorld) {
          await window.OmniGameWorld.renderGameWorld();
        } else {
          await window.OmniGames?.renderGamesHub?.();
        }
      } else if (route === 'battle') {
        await window.OmniSocialLMS?.renderBattleOnly?.(resolvedArg || null);
      } else if (route === 'classroom') {
        await window.OmniSocialLMS?.renderClassroomOnly?.(resolvedArg || null);
      } else if (route === 'pricing') {
        await window.OmniModulesV12?.renderPricingView?.();
      } else if (route === 'writing-academy') {
        await window.OmniUltra?.renderWritingAcademyView?.(resolvedArg || null);
      } else if (route === 'knowledge') {
        await window.OmniUltra?.renderKnowledgeView?.();
      } else if (route === 'admin') {
        await window.OmniModulesV12?.renderAdminView?.();
      }
    } catch (err) {
      console.error('Router view load error:', err);
    }

    if (window.lucide?.createIcons) {
      window.lucide.createIcons();
    }
  }

  window.OmniRouter = {
    go,
    syncAdminNavVisibility,
    syncSidebarActivePill,
    isAdminUser,
  };
})();
