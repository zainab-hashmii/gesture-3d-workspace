"""Shared logical canvas and geometry-derived outlines."""

import cv2
import numpy as np
import pygame as pg
from OpenGL.GL import *
from OpenGL.GLU import gluProject
from .graphics.camera import apply_camera, setup_projection
from .graphics.renderer import initialize_graphics, apply_lighting
from .graphics.tabletop import compile_scene, render_table
from .graphics.picking import pick_at_preview_xy

W, H = 1366, 768
VIEW = pg.Rect(204, 62, W - 478, H - 106)
INK, PANEL, WHITE = "#140f1c", "#21192c", "#faf6ff"
LINE, LILAC, CYAN = "#ad99bf", "#d3a6ff", "#54f6fa"


class View:
    def __init__(self):
        initialize_graphics()
        self.lists = compile_scene()
        self.cache = {}
        self.zoom = 1
        self.resize()

    def resize(self):
        w, h = pg.display.get_window_size()
        # Bound control density independently of available scene width.
        dpi = 1
        try:
            import ctypes

            dpi = ctypes.windll.user32.GetDpiForWindow(pg.display.get_wm_info()["window"]) / 96
        except (AttributeError, KeyError):
            pass
        self.k = max(0.05, min(w / W, h / H, max(1, dpi, (h / H) ** 0.5)))
        self.width, self.height = round(w / self.k), round(h / self.k)
        self.offset = (0, 0)
        self.ui = pg.Surface((self.width, self.height), pg.SRCALPHA)
        VIEW.update(204, 62, self.width - 478, self.height - 106)
        self.box = tuple(
            round(o + n * self.k)
            for o, n in zip(
                (*self.offset, 0, 0), (VIEW.x, self.height - VIEW.bottom, VIEW.w, VIEW.h)
            )
        )
        self.cache.clear()
        self.prepare()

    def logical(self, pos):
        return tuple(round((a - b) / self.k) for a, b in zip(pos, self.offset))

    def prepare(self):
        x, y, w, h = self.box
        setup_projection(w, h)
        glViewport(x, y, w, h)
        apply_camera()
        self.scale = self.zoom * min(1, VIEW.w / VIEW.h / 1.25)
        glScalef(self.scale, self.scale, self.scale)
        apply_lighting()

    def pick(self, pos, controls):
        return pick_at_preview_xy(
            ((pos[0] - VIEW.x) / VIEW.w, (pos[1] - VIEW.y) / VIEW.h), controls
        )

    def contours(self, obj, target):
        # Render in isolation with self-occlusion. Read only the neighbourhood
        # of the projected centre. Final scene clears these temporary passes.
        key = obj.object_id, target
        matrix = obj.opengl_matrix()
        stamp = matrix.tobytes(), self.zoom
        if key in self.cache and self.cache[key][0] == stamp:
            return self.cache[key][1]
        x, y, w, h = self.box
        cx, cy, _ = gluProject(*obj.position)
        r = int(h * 0.19 * obj.scale)
        l, b = max(x, int(cx) - r), max(y, int(cy) - r)
        rw, rh = min(x + w, int(cx) + r) - l, min(y + h, int(cy) + r) - b
        if min(rw, rh) <= 0:
            return []
        glClear(GL_DEPTH_BUFFER_BIT)
        glEnable(GL_DEPTH_TEST)
        glPushMatrix()
        glMultMatrixf(matrix)
        glCallList(self.lists[obj.object_id])
        glPopMatrix()
        depth = np.frombuffer(
            glReadPixels(l, b, rw, rh, GL_DEPTH_COMPONENT, GL_FLOAT), np.float32
        ).reshape(rh, rw)
        masks = [(depth < 0.99999).astype("uint8")]
        if target and obj.object_id == "sphere-1":
            # Lens protrudes beyond local Z=.30. Unproject visible fragments.
            mv = np.array(glGetDoublev(GL_MODELVIEW_MATRIX)).T
            proj = np.array(glGetDoublev(GL_PROJECTION_MATRIX)).T
            inv = np.linalg.inv(proj @ mv @ matrix.reshape(4, 4).T)
            j, i = np.indices(depth.shape)
            clip = np.stack(
                (
                    2 * (i + l + 0.5 - x) / w - 1,
                    2 * (j + b + 0.5 - y) / h - 1,
                    depth * 2 - 1,
                    np.ones_like(depth),
                ),
                axis=-1,
            )
            masks.append(((clip @ inv[2]) > 0.30 * (clip @ inv[3])).astype("uint8"))
        paths = []
        for mask in masks:
            for c in cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[0]:
                if len(c) < 24 * self.k:
                    continue
                p = c[:, 0, :].astype(float)
                p[:, 0] = VIEW.x + (p[:, 0] + l - x) * VIEW.w / w
                p[:, 1] = VIEW.bottom - (p[:, 1] + b - y) * VIEW.h / h
                paths.append(p.round().astype(int).tolist())
        self.cache[key] = stamp, paths
        return paths

    def scene(self, controls, targets, matched, label):
        self.prepare()
        self.ui.fill((0, 0, 0, 0))
        self.ui.set_clip(VIEW)
        if controls.selected_object:
            for path in self.contours(controls.selected_object, False):
                pg.draw.lines(self.ui, INK, True, path, 8)
                pg.draw.lines(self.ui, LILAC, True, path, 5)
        for name, obj in targets:
            paths = self.contours(obj, True)
            if not paths:
                continue
            done = obj.object_id in matched
            for path in paths:
                pg.draw.lines(self.ui, INK, True, path, 6)
                if done:
                    pg.draw.lines(self.ui, CYAN, True, path, 2)
                else:
                    step = max(4, round(14 * self.k))
                    for n in range(0, len(path) - 1, step):
                        pg.draw.lines(self.ui, CYAN, False, path[n : n + int(0.64 * step)], 3)
            p = np.vstack(paths)
            label(
                name + ("  ✓" if done else " target"), int(p[:, 0].mean()), int(p[:, 1].min()) - 32
            )
        self.ui.set_clip(None)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        render_table(controls, self.lists)

    def present(self):
        glPushAttrib(GL_ALL_ATTRIB_BITS)
        glViewport(0, 0, *pg.display.get_window_size())
        glDisable(GL_LIGHTING)
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glWindowPos2i(*map(round, self.offset))
        glPixelZoom(self.k, self.k)
        glDrawPixels(
            self.width,
            self.height,
            GL_RGBA,
            GL_UNSIGNED_BYTE,
            pg.image.tostring(self.ui, "RGBA", True),
        )
        glPopAttrib()
