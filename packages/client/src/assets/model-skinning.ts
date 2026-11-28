import { ShaderChunk } from 'three';

// The GLBs pack their strongest bone first. Keep all four influences supported,
// but don't read four texels from the bone palette for an unused influence.
// Patch the common chunk so the depth and colour passes use the same pose.
ShaderChunk.skinbase_vertex = /* glsl */`
  #ifdef USE_SKINNING
    mat4 boneMatX = getBoneMatrix( skinIndex.x );
    mat4 boneMatY = mat4( 0.0 );
    mat4 boneMatZ = mat4( 0.0 );
    mat4 boneMatW = mat4( 0.0 );
    if ( skinWeight.y != 0.0 ) boneMatY = getBoneMatrix( skinIndex.y );
    if ( skinWeight.z != 0.0 ) boneMatZ = getBoneMatrix( skinIndex.z );
    if ( skinWeight.w != 0.0 ) boneMatW = getBoneMatrix( skinIndex.w );
  #endif
`;
