// Event and expected state come from the running JavaScript controller.
// The bench drives only the module's public ports.
`timescale 1ns/1ps
`default_nettype none

module playback_tb;
    logic clk = 0;
    logic [2:0] command;
    logic signed [11:0] requested_frame, age_ms;
    logic signed [14:0] angle_centideg;
    logic signed [10:0] setting_centikpa;
    logic frame_present, values_present;
    wire [1:0] mode;
    wire [10:0] frame_index;

    playback dut (.*);

    integer fd, read_fields, rows, count;
    integer expected_mode, expected_frame;
    string vectors;
    initial begin
        if (!$value$plusargs("vectors=%s", vectors)) $fatal(1, "Missing input path");
        if (!$value$plusargs("rows=%d", rows) || rows <= 0) $fatal(1, "Missing row count");
        fd = $fopen(vectors, "r");
        if (fd == 0) $fatal(1, "Cannot open input");
        for (count = 1; count <= rows; count = count + 1) begin
            read_fields = $fscanf(fd, "%d %d %d %d %d %d %d %d %d",
                command, requested_frame, age_ms, angle_centideg, setting_centikpa,
                frame_present, values_present, expected_mode, expected_frame);
            if (read_fields != 9) $fatal(1, "Malformed input at row %0d", count);
            #1 clk = 1;
            #1 clk = 0;
            if (mode !== expected_mode[1:0] || frame_index !== expected_frame[10:0])
                $fatal(1, "row=%0d expected=%0d/%0d actual=%0d/%0d",
                    count, expected_mode, expected_frame, mode, frame_index);
        end
        if ($fscanf(fd, "%s", vectors) == 1) $fatal(1, "Trailing input");
        $fclose(fd);
        $display("PASS rows=%0d", rows);
        $finish;
    end
endmodule

`default_nettype wire
