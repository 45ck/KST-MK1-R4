// Simulation-only frame counter for the Kestrel desktop animation.
// Deliver RESET on the first rising edge. Each subsequent edge consumes
// exactly one replay event from the testbench.
`timescale 1ns/1ps
`default_nettype none

module playback (
    input  logic clk,
    input  logic [2:0] command,
    input  logic signed [11:0] requested_frame,
    input  logic signed [11:0] age_ms,
    input  logic signed [14:0] angle_centideg,
    input  logic signed [10:0] setting_centikpa,
    input  logic frame_present,
    input  logic values_present,
    output logic [1:0] mode,
    output logic [10:0] frame_index
);
    localparam logic [2:0] RESET = 0, PLAY = 1, PAUSE = 2, SEEK = 3, SAMPLE = 4;
    localparam logic [1:0] PAUSED = 0, PLAYING = 1, COMPLETE = 2, FAULT = 3;
    localparam logic signed [11:0] LAST = 12'sd1200;

    wire valid_frame = frame_present && requested_frame >= 0 && requested_frame <= LAST;
    wire valid_sample = valid_frame && values_present &&
        (requested_frame == $signed({1'b0, frame_index}) + 12'sd1) &&
        (age_ms >= 0 && age_ms <= 100) &&
        (angle_centideg >= 0 && angle_centideg <= 12000) &&
        (setting_centikpa >= 0 && setting_centikpa <= 800);

    always_ff @(posedge clk) begin
        if (command == RESET) begin
            frame_index <= 0;
            mode <= PAUSED;
        end else if (mode != FAULT) begin
            case (command)
                PLAY: if (mode == PAUSED) mode <= PLAYING;
                PAUSE: if (mode == PLAYING) mode <= PAUSED;
                SEEK: begin
                    if (!valid_frame) begin
                        mode <= FAULT;
                    end else begin
                        frame_index <= requested_frame[10:0];
                        mode <= (requested_frame == LAST) ? COMPLETE : PAUSED;
                    end
                end
                SAMPLE: if (mode == PLAYING) begin
                    if (!valid_sample) begin
                        mode <= FAULT;
                    end else begin
                        frame_index <= requested_frame[10:0];
                        if (requested_frame == LAST) mode <= COMPLETE;
                    end
                end
                default: ; // Reserved opcodes hold the previous state.
            endcase
        end
    end
endmodule

`default_nettype wire
