import unittest
from transformer import initialize, forward, backward, np


class TransformerTest(unittest.TestCase):
    def test_padding(self):
        w = initialize(5, 3)
        p, cache = forward(w, np.array([[1, 2, 0]]))
        a = cache[5]
        np.testing.assert_allclose(a.sum(-1), 1, atol=1e-6)
        np.testing.assert_equal(a[:, :, 2], 0)
        short, _ = forward(w, np.array([[1, 2]]))
        np.testing.assert_allclose(short, p, atol=1e-6)

    def test_gradients(self):
        # 每张表抽取梯度最大的元素，比较反向传播与数值微分。
        w = {k: v.astype(float) for k, v in initialize(5, 3).items()}
        ids = np.array([[1, 2, 1], [3, 1, 0]])
        targets = np.eye(3)[[0, 2]]

        def loss():
            p, _ = forward(w, ids)
            return -(targets * np.log(p)).sum() / len(ids)

        p, cache = forward(w, ids)
        gradients = backward(w, p, targets, cache)
        self.assertEqual(set(w), set(gradients))
        for key, g in gradients.items():
            idx = np.unravel_index(abs(g).argmax(), g.shape)
            old = w[key][idx]
            eps = 1e-6
            w[key][idx] = old + eps
            plus = loss()
            w[key][idx] = old - eps
            minus = loss()
            w[key][idx] = old
            self.assertAlmostEqual(g[idx], (plus - minus)/(2*eps), places=6, msg=key)

