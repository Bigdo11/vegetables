import torch

from predict.torch_models import TCNNet, TiDENet, load_tcn, load_tide


def test_tcn_forward_shape():
    model = TCNNet(input_dim=46, num_channels=[8, 8], kernel_size=3, dropout=0.1)
    model.eval()
    x = torch.randn(4, 20, 46)
    out = model(x)
    assert out.shape == (4,)


def test_tide_forward_shape():
    model = TiDENet(
        input_dim=46, seq_len=20, hidden_dim=16, encoder_layers=2, decoder_layers=2, dropout=0.1
    )
    model.eval()
    x = torch.randn(4, 20, 46)
    out = model(x)
    assert out.shape == (4,)


def test_load_tcn_round_trip(tmp_path):
    model = TCNNet(input_dim=46, num_channels=[8, 8], kernel_size=3, dropout=0.1)
    model.eval()
    path = tmp_path / "999_tcn_7d.pt"
    torch.save(
        {"state_dict": model.state_dict(), "config": {
            "input_dim": 46, "num_channels": [8, 8], "kernel_size": 3, "dropout": 0.1,
        }},
        path,
    )

    loaded, cfg = load_tcn(path)
    assert cfg["input_dim"] == 46
    x = torch.randn(2, 15, 46)
    with torch.no_grad():
        expected = model(x)
        actual = loaded(x)
    assert torch.allclose(expected, actual)


def test_load_tide_round_trip(tmp_path):
    model = TiDENet(
        input_dim=46, seq_len=30, hidden_dim=16, encoder_layers=2, decoder_layers=2, dropout=0.1
    )
    model.eval()
    path = tmp_path / "999_tide_7d.pt"
    torch.save(
        {"state_dict": model.state_dict(), "config": {
            "input_dim": 46, "seq_len": 30, "hidden_dim": 16,
            "encoder_layers": 2, "decoder_layers": 2, "dropout": 0.1,
        }},
        path,
    )

    loaded, cfg = load_tide(path)
    assert cfg["seq_len"] == 30
    x = torch.randn(2, 30, 46)
    with torch.no_grad():
        expected = model(x)
        actual = loaded(x)
    assert torch.allclose(expected, actual)
