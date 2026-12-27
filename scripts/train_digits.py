"""Train the small digit classifier offline. PyTorch is a build-only dependency.

Usage: python scripts/train_digits.py /path/to/mnist.npz
Only the MNIST training split supplies weights. No user images are used.
"""
from pathlib import Path
import argparse
import hashlib
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

SOURCE = 'https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz'
DIGEST = '731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1'
DEFAULT = Path(__file__).resolve().parents[1] / 'models' / 'digits.npz'


def augment(images):
    """Small rotations, changes in pen width, slant, scale and position."""
    n = len(images)
    affine = torch.eye(2, 3).repeat(n, 1, 1)
    theta = torch.rand(n) * 0.36 - 0.18
    affine[:, 0, 0] += torch.rand(n) * .30 - .15
    affine[:, 1, 1] += torch.rand(n) * .20 - .1
    affine[:, 0, 1] = theta + torch.rand(n) * .26 - .13
    affine[:, 1, 0] = -theta
    affine[:, :, 2] = torch.rand(n, 2) * .13 - .065
    grid = F.affine_grid(affine, images.size(), align_corners=False)
    x = F.grid_sample(images, grid, align_corners=False)
    width = torch.rand(n, 1, 1, 1) * .95 - .58
    edge = torch.where(width > 0, F.max_pool2d(x, 3, 1, 1), -F.max_pool2d(-x, 3, 1, 1))
    return x + width.abs() * (edge - x)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('data', type=Path, help=SOURCE)
    parser.add_argument('--epochs', type=int, default=5)
    parser.add_argument('--out', default=DEFAULT, type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.data.read_bytes()).hexdigest() != DIGEST:
        raise ValueError('Unexpected MNIST checksum')
    torch.set_num_threads(3)
    torch.manual_seed(905)
    with np.load(args.data, allow_pickle=False) as data:
        x = torch.tensor(data['x_train']).float()[:, None] / 255
        y = torch.tensor(data['y_train']).long()
    net = nn.Sequential(nn.Conv2d(1, 12, 5, padding=2), nn.ReLU(), nn.MaxPool2d(2),
                        nn.Conv2d(12, 24, 3, padding=1), nn.ReLU(), nn.MaxPool2d(2),
                        nn.Flatten(), nn.Linear(24 * 7 * 7, 80), nn.ReLU(),
                        nn.Dropout(.22), nn.Linear(80, 10))
    optimizer = torch.optim.AdamW(net.parameters(), lr=.003)
    for epoch in range(args.epochs):
        if epoch == 3:
            optimizer.param_groups[0]['lr'] = .001
        start = time.monotonic()
        hits = 0
        for idx in torch.randperm(len(x)).split(192):
            optimizer.zero_grad(set_to_none=True)
            outputs = net(augment(x[idx]))
            loss = F.cross_entropy(outputs, y[idx])
            loss.backward()
            optimizer.step()
            hits += (outputs.argmax(1) == y[idx]).sum().item()
        weights = {name: value.detach().numpy() for name, value in net.state_dict().items()}
        args.out.parent.mkdir(exist_ok=True, parents=True)
        tmp = args.out.with_suffix('.new.npz')
        np.savez_compressed(tmp, **weights)
        tmp.replace(args.out)
        print(f'Epoch {epoch + 1}: training {hits}/{len(x)}, {time.monotonic()-start:.1f}s', flush=True)


if __name__ == '__main__':
    main()
