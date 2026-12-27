// How much of a light something catches by the way it faces (the films' _n and _pn pictures: tools/blender/render_arena.py faces, clips.py facing).
// to: from it to the light, n: which way it faces, see: which way we are; gloss: how much of a glint there is on it. About 1 right by the light, as
// it was before anything had a side; its far side is left in the dark, and the change from one to the other is half a pen's (it steps).
float caught(vec3 to, vec3 n, vec3 see, float gloss, float fall) {
	float far = length(to);
	vec3 l = to / max(far, 0.001);
	float a = dot(n, l);
	float side = mix(smoothstep(-0.25, 1.0, a), smoothstep(0.14, 0.32, a), 0.35);
	float glint = gloss * pow(max(dot(n, normalize(l + see)), 0.0), 40.0);
	return (0.12 + 1.35 * side + 2.5 * glint) / (1.0 + far * far * fall);
}
