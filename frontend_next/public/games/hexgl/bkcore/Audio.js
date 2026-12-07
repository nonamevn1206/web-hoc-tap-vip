var bkcore = bkcore || {};
bkcore.Audio = {};
bkcore.Audio.sounds = {};
bkcore.Audio.init = function(){
	if(window.AudioContext||window.webkitAudioContext){
		bkcore.Audio._ctx = new (window.AudioContext||window.webkitAudioContext)();
		bkcore.Audio._panner = bkcore.Audio._ctx.createPanner();
		bkcore.Audio._panner.connect(bkcore.Audio._ctx.destination);
	} else {
		bkcore.Audio._ctx = null;
	}
	bkcore.Audio.posMultipler = 1.5;
};
bkcore.Audio.init();
bkcore.Audio.addSound = function(src, id, loop, callback, usePanner){
	var ctx = bkcore.Audio._ctx;
	var cbCalled = false;
	function done(){ if(!cbCalled){ cbCalled = true; if(typeof callback === 'function') callback(); } }
	if(ctx){
		var audio = { src: null, gainNode: null, bufferNode: null, loop: loop };
		var xhr = new XMLHttpRequest();
		xhr.responseType = 'arraybuffer';
		xhr.onload = function(){
			if(!xhr.response || xhr.status >= 400){ done(); return; }
			try {
				ctx.decodeAudioData(xhr.response, function(b){
					var gainNode = ctx.createGain();
					gainNode.connect(usePanner === true ? bkcore.Audio._panner : ctx.destination);
					audio.src = b;
					audio.gainNode = gainNode;
					done();
				}, function(){ done(); });
			} catch(_) { done(); }
		};
		xhr.onerror = done;
		xhr.open('GET', src, true);
		xhr.send(null);
		bkcore.Audio.sounds[id] = audio;
	} else {
		var el = new Audio();
		el.addEventListener('canplay', function(){ el.pause(); el.currentTime = 0; done(); }, false);
		el.addEventListener('error', done, false);
		el.loop = loop;
		el.src = src;
		bkcore.Audio.sounds[id] = el;
	}
};
bkcore.Audio.play = function(id){
	var ctx = bkcore.Audio._ctx;
	var snd = bkcore.Audio.sounds[id];
	if(!snd) return;
	if(ctx){
		if(ctx.state === 'suspended' && typeof ctx.resume === 'function'){ try{ ctx.resume(); }catch(_){} }
		if(!snd.src || !snd.gainNode) return;
		var sound = ctx.createBufferSource();
		sound.connect(snd.gainNode);
		sound.buffer = snd.src;
		sound.loop = snd.loop;
		snd.gainNode.gain.value = 1;
		snd.bufferNode = sound;
		sound.start ? sound.start(0) : sound.noteOn(0);
	} else if(typeof snd.play === 'function'){
		if(snd.currentTime > 0){ snd.pause(); snd.currentTime = 0; }
		snd.play().catch(function(){});
	}
};
bkcore.Audio.stop = function(id){
	var ctx = bkcore.Audio._ctx;
	var snd = bkcore.Audio.sounds[id];
	if(!snd) return;
	if(ctx){
		if(snd.bufferNode !== null){
			try { snd.bufferNode.stop ? snd.bufferNode.stop(ctx.currentTime) : snd.bufferNode.noteOff(ctx.currentTime); } catch(_){}
		}
	} else if(typeof snd.pause === 'function'){
		snd.pause();
		snd.currentTime = 0;
	}
};
bkcore.Audio.volume = function(id, volume){
	var ctx = bkcore.Audio._ctx;
	var snd = bkcore.Audio.sounds[id];
	if(!snd) return;
	if(ctx){ if(snd.gainNode) snd.gainNode.gain.value = volume; } else { snd.volume = volume; }
};
bkcore.Audio.setListenerPos = function(vec){
	if(bkcore.Audio._ctx && bkcore.Audio._panner){
		var panner = bkcore.Audio._panner;
		var vec2 = vec.normalize();
		panner.setPosition(vec2.x * bkcore.Audio.posMultipler, vec2.y * bkcore.Audio.posMultipler, vec2.z * bkcore.Audio.posMultipler);
	}
};
bkcore.Audio.setListenerVelocity = function(){};
