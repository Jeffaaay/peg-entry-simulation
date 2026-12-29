"""Offscreen OpenGL camera for the translational fixture in fixture.xml."""
import os
from pathlib import Path

os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
from mujoco.egl import GLContext
from OpenGL import GL as gl
from OpenGL.GL.shaders import compileProgram, compileShader
from PIL import Image

VERTEX = """#version 330 core
void main(){
    vec2 p = vec2(float((gl_VertexID<<1)&2),float(gl_VertexID&2));
    gl_Position = vec4(2.*p-1.,0.,1.);
}
"""


class Camera:
    def __init__(self, width, height, zoom):
        self.width, self.height = width, height
        self.ctx = GLContext(width, height)
        self.ctx.make_current()
        self.buffer = gl.glGenFramebuffers(1)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.buffer)
        color = gl.glGenRenderbuffers(1)
        gl.glBindRenderbuffer(gl.GL_RENDERBUFFER, color)
        gl.glRenderbufferStorage(gl.GL_RENDERBUFFER, gl.GL_RGBA8, width, height)
        gl.glFramebufferRenderbuffer(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                                     gl.GL_RENDERBUFFER, color)
        assert gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER) == gl.GL_FRAMEBUFFER_COMPLETE
        frag = Path(__file__).with_name("fixture.frag").read_text()
        program = compileProgram(compileShader(VERTEX, gl.GL_VERTEX_SHADER),
                                 compileShader(frag, gl.GL_FRAGMENT_SHADER))
        gl.glUseProgram(program)
        gl.glBindVertexArray(gl.glGenVertexArrays(1))
        gl.glViewport(0, 0, width, height)
        gl.glUniform2f(gl.glGetUniformLocation(program, "size"), width, height)
        gl.glUniform1f(gl.glGetUniformLocation(program, "zoom"), zoom)
        gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
        self.pose = gl.glGetUniformLocation(program, "peg")

    def render(self, x, y, depth):
        gl.glUniform3f(self.pose, x, y, depth)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        data = gl.glReadPixels(0, 0, self.width, self.height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
        return Image.frombytes("RGB", (self.width, self.height), data)

    def close(self):
        self.ctx.free()
