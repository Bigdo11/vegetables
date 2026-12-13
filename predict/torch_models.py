"""TCN/TiDE 추론용 PyTorch 모델 재구현.

saved_models/{code}_tcn_{h}.pt, {code}_tide_{h}.pt는 학습 노트북
(OptunaTraining_Colab.ipynb, GroupOptuna_Colab.ipynb)에서 학습됐다.
체크포인트에는 state_dict와 그 모델의 실제 하이퍼파라미터(config)가
함께 저장돼 있어서, 아래 클래스들만 노트북과 똑같이 재구현하면 별도
설정 파일 없이 체크포인트만으로 정확히 복원할 수 있다.

주의: config['seq_len']은 (그리고 TCN의 구조 하이퍼파라미터도) 품목별로
다르다 — Optuna로 튜닝됐기 때문. 절대 기본값을 하드코딩하지 말고 항상
체크포인트의 config를 그대로 써야 한다.
"""
from __future__ import annotations

import torch
import torch.nn as nn


class _CausalConv1d(nn.Module):
    """인과 컨볼루션: 미래 정보 누수 방지"""

    def __init__(self, in_ch, out_ch, kernel_size, dilation):
        super().__init__()
        self.padding = (kernel_size - 1) * dilation
        self.conv = nn.Conv1d(
            in_ch, out_ch, kernel_size, padding=self.padding, dilation=dilation
        )

    def forward(self, x):
        out = self.conv(x)
        if self.padding > 0:
            out = out[:, :, : -self.padding]
        return out


class _TCNBlock(nn.Module):
    """TCN 잔차 블록: 2개의 Dilated Causal Conv + Residual"""

    def __init__(self, in_ch, out_ch, kernel_size, dilation, dropout=0.2):
        super().__init__()
        self.conv1 = _CausalConv1d(in_ch, out_ch, kernel_size, dilation)
        self.conv2 = _CausalConv1d(out_ch, out_ch, kernel_size, dilation)
        self.bn1 = nn.BatchNorm1d(out_ch)
        self.bn2 = nn.BatchNorm1d(out_ch)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)
        self.residual = nn.Conv1d(in_ch, out_ch, 1) if in_ch != out_ch else nn.Identity()

    def forward(self, x):
        out = self.dropout(self.relu(self.bn1(self.conv1(x))))
        out = self.dropout(self.relu(self.bn2(self.conv2(out))))
        return out + self.residual(x)


class TCNNet(nn.Module):
    def __init__(self, input_dim, num_channels, kernel_size, dropout):
        super().__init__()
        layers = []
        for i, out_ch in enumerate(num_channels):
            in_ch = input_dim if i == 0 else num_channels[i - 1]
            dilation = 2 ** i
            layers.append(_TCNBlock(in_ch, out_ch, kernel_size, dilation, dropout))
        self.network = nn.Sequential(*layers)
        self.fc = nn.Linear(num_channels[-1], 1)

    def forward(self, x):
        # x: (batch, seq_len, features) -> (batch, features, seq_len)
        out = self.network(x.transpose(1, 2))
        out = out[:, :, -1]
        return self.fc(out).squeeze(-1)


class TiDENet(nn.Module):
    def __init__(self, input_dim, seq_len, hidden_dim, encoder_layers, decoder_layers, dropout):
        super().__init__()
        self.seq_len = seq_len
        self.input_dim = input_dim

        self.feature_proj = nn.Sequential(
            nn.Linear(input_dim, hidden_dim), nn.ReLU(), nn.Dropout(dropout)
        )

        encoder = []
        enc_input_dim = hidden_dim * seq_len
        for i in range(encoder_layers):
            out_dim = hidden_dim
            encoder.extend([
                nn.Linear(enc_input_dim if i == 0 else hidden_dim, out_dim),
                nn.ReLU(),
                nn.LayerNorm(out_dim),
                nn.Dropout(dropout),
            ])
        self.encoder = nn.Sequential(*encoder)

        decoder = []
        for i in range(decoder_layers):
            in_d = hidden_dim
            out_d = hidden_dim if i < decoder_layers - 1 else 1
            decoder.append(nn.Linear(in_d, out_d))
            if i < decoder_layers - 1:
                decoder.extend([nn.ReLU(), nn.Dropout(dropout)])
        self.decoder = nn.Sequential(*decoder)

        self.residual_weight = nn.Parameter(torch.ones(1) * 0.5)

    def forward(self, x):
        # x: (batch, seq_len, input_dim)
        batch_size = x.size(0)
        projected = self.feature_proj(x)
        flat = projected.reshape(batch_size, -1)
        encoded = self.encoder(flat)
        output = self.decoder(encoded).squeeze(-1)
        last_price = x[:, -1, 0]
        output = output + self.residual_weight * last_price
        return output


def load_tcn(path) -> tuple[TCNNet, dict]:
    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    cfg = ckpt["config"]
    model = TCNNet(
        input_dim=cfg["input_dim"],
        num_channels=cfg["num_channels"],
        kernel_size=cfg["kernel_size"],
        dropout=cfg["dropout"],
    )
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, cfg


def load_tide(path) -> tuple[TiDENet, dict]:
    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    cfg = ckpt["config"]
    model = TiDENet(
        input_dim=cfg["input_dim"],
        seq_len=cfg["seq_len"],
        hidden_dim=cfg["hidden_dim"],
        encoder_layers=cfg["encoder_layers"],
        decoder_layers=cfg["decoder_layers"],
        dropout=cfg["dropout"],
    )
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, cfg
