
const DEFAULT_THRESHOLD = 20

// params for analysis
let probe_type = "single-broken"
let job = "align"
let probe = ""
let probe_other = ""
let thresh = 0
let lower_bound = 0
let upper_bound = 0

// state
let state = 0
const STATE_PROBES_LOADED = 1
const STATE_THRESH_SELECTED = 2
const STATE_LOWER_BOUND_SELECTED = 3
const STATE_UPPER_BOUND_SELECTED = 4
const STATE_ALIGNED = 5
const STATE_SLICED = 6
const STATE_POINTCLOUD = 7
const STATE_DONE = 42


function load_probes() {
    $("#step1").prop('disabled', true)
    $("#step2").prop('disabled', true)
    $("#step3").prop('disabled', true)
    $("#step4").prop('disabled', true)
    fetch('/load_probes?' + new URLSearchParams({
        type: probe_type,
        job: job,
        dataset: probe,
        dataset_other: probe_other,
    }))
        .then(response => {
            if (!response.ok)
                throw new Error('Server returned ' + response.status);
        })
        .catch(error => printMessage({info: {text: error}}));
}

function get_image(src) {
    let img = new Image();
    img.onload = function() {
        let canvas = $("#canvas")[0];
        let ctx = canvas.getContext("2d");
        canvas.width = img.width;
        canvas.height = img.height;
        ctx.drawImage(img, 0, 0);
    }
    img.src = src
}

let get_threshold_image = debounce((thresh) => {
    get_image('/threshold.png?' + new URLSearchParams({
        threshold: thresh
    }));
}, 100);

let get_aligned_image = debounce((idx) => {
    get_image('/aligned.jpg?' + new URLSearchParams({
        idx: idx
    }));
}, 100);

let get_slice_image = debounce((idx) => {
    get_image('/slice.png?' + new URLSearchParams({
        idx: idx
    }));
}, 100);

function start_analysis() {
    fetch('/analysis?' + new URLSearchParams({
        type: probe_type,
        job: job,
        thresh: thresh,
        lower_bound: lower_bound,
        upper_bound: upper_bound
    }))
        .then(response => {
            if (!response.ok)
                throw new Error('Server returned ' + response.status);
        })
        .catch(error => printMessage({info: {text: error}}));
}

function save_aligned() {
    fetch('/save-aligned')
        .then(response => {
            if (!response.ok)
                throw new Error('Server returned ' + response.status);
        })
        .catch(error => printMessage({info: {text: error}}));
}

document.addEventListener("DOMContentLoaded", function() {
    // generate random user id cookie
    let session_id = Math.random().toString(36).substring(2, 15)
    document.cookie = `session_id=${session_id}; path=/`;
    // event handlers
    $("#step1").on("change", handleProbeTypeSelected);
    $("#step3").on("change", handleProbeSelected);
    $("#step4").on("change", handleOtherProbeSelected);
    $("#thresh").on("input", (elem) => { get_threshold_image(elem.target.value); $("#thresh-value").text(elem.target.value); })
    $('#confirm-thresh').on("click", () => updateState(STATE_THRESH_SELECTED));
    $("#probe-wrapper").on("mousemove", updateLinePosition);
    $("#probe-wrapper").on("click", (event) => {
        if (state == STATE_THRESH_SELECTED) {
            updateState(STATE_LOWER_BOUND_SELECTED);
        } else if (state == STATE_LOWER_BOUND_SELECTED) {
            updateState(STATE_UPPER_BOUND_SELECTED);
        }
    });
    $('#save-aligned').on("click", () => {
        save_aligned();
    });
    $('#gen-slices').on("click", () => {
        job = "slices";
        start_analysis();
    });
    $('#gen-pointcloud').on("click", () => {
        job = "pointcloud";
        start_analysis();
    });

    // connect web socket
    let ws = new WebSocket("ws://" + window.location.hostname + ":5001/?session_id=" + session_id);
    ws.onopen = function() {
        console.log("WebSocket opened");
    }
    ws.onmessage = function(event) {
        let message = JSON.parse(event.data);
        if ("state" in message)
            updateState(message["state"])
        else
            printMessage(message);
    };
});

function updateState(new_state) {
    state = new_state;
    if (state === STATE_PROBES_LOADED) {
        $("#threshold-finder").prop("hidden", false);
        $("#instruction").text("Adjust the threshold for fore- / background classification");
        get_threshold_image(DEFAULT_THRESHOLD);
    }
    if (state == STATE_THRESH_SELECTED) {
        thresh = $("#thresh").val();
        $('#line').prop("hidden", false);
        $('#threshold-finder').prop("hidden", true);
        $("#instruction").text("Select the lower linear object gauge boundary");
        printMessage({info: {text: "Threshold selected: " + thresh}});
    }
    if (state == STATE_LOWER_BOUND_SELECTED) {
        lower_bound = $('#canvas').height() - Math.round($('#line').position().top);
        drawLineOnCanvas();
        $("#instruction").text("Select the upper linear object gauge boundary");
        printMessage({info: {text: "Lower bound selected: " + lower_bound}});
    }
    if (state == STATE_UPPER_BOUND_SELECTED) {
        upper_bound = $('#canvas').height() - Math.round($('#line').position().top);
        drawLineOnCanvas();
        $('#line').prop("hidden", true);
        $("#instruction").text("");
        printMessage({info: {text: "Upper bound selected: " + upper_bound}});
        start_analysis();
    }
    if (state == STATE_ALIGNED) {
        printMessage({info: {text: "Probes aligned"}});
        $("#image-view").prop("hidden", false);
        $('#save-aligned').prop("hidden", false);
        $('#gen-slices').prop("hidden", false);
        $('#dl-slices').prop("hidden", true);
        $('#gen-pointcloud').prop("hidden", false);
        $("#im-idx").off("input").on("input", (elem) => { get_aligned_image(elem.target.value); $("#im-idx-value").text(elem.target.value); })
        get_aligned_image(0);
    }
    if (state == STATE_SLICED) {
        printMessage({info: {text: "Probe slices generated"}});
        $("#image-view").prop("hidden", false);
        $('#save-aligned').prop("hidden", true);
        $('#gen-slices').prop("hidden", true);
        $('#dl-slices').prop("hidden", false);
        $('#gen-pointcloud').prop("hidden", false);
        $("#im-idx").off("input").on("input", (elem) => { get_slice_image(elem.target.value); $("#im-idx-value").text(elem.target.value); })
        get_slice_image(0);
    }
    if (state == STATE_POINTCLOUD) {
        var customEvent = new CustomEvent("loadMesh", {
            detail: '/mesh.ply'
        });
        document.dispatchEvent(customEvent);
        $('#canvas').prop("hidden", true);
        $('#image-view').prop("hidden", true);
    }
}

function updateLinePosition(event) {
    let canvas = $("#canvas")[0];
    const rect = canvas.getBoundingClientRect();
    const mouseY = event.clientY - rect.top;
    $('#line')[0].style.top = mouseY + 'px';
}

function drawLineOnCanvas() {
    let pos = Math.round($('#line').position().top);
    let canvas = $("#canvas")[0];
    let ctx = canvas.getContext("2d");
    ctx.beginPath();
    ctx.strokeStyle = "hotpink";
    ctx.lineWidth = 1;
    ctx.moveTo(0, pos);
    ctx.lineTo(canvas.width, pos);
    ctx.stroke();
}

function handleProbeTypeSelected() {
    probe_type = this.value;
    let register = probe_type === "double-broken";
    //$('#step2 option[value="register"]').prop("disabled", !register);
    // other probe only needed for double-broken
    $("#probe-other").prop("hidden", probe_type !== "double-broken");
    $("#step3").prop("disabled", false);
}

function handleProbeSelected() {
    probe = this.value;
    if (probe_type === "double-broken") {
        $("#step4").prop("disabled", false);
        // disable option with the same value as the selected probe
        $("#step4 option[value=\"" + probe + "\"]").prop("disabled", true);
    } else {
        load_probes();
    }
}

function handleOtherProbeSelected() {
    probe_other = this.value;
    load_probes();
}

function printMessage(message) {
    if ("info" in message) {
        let p = document.createElement("div");
        p.innerHTML = message.info.text;
        document.getElementById("log").append(p);
    }
    if ("progress" in message) {
        let progress_id = message.progress.text.hashCode();
        if ($('#' + progress_id).length === 0) {
            let progress = $('#progress-template').clone().prop('id', progress_id).prop('hidden', false)[0];
            progress.innerHTML = message.progress.text + progress.innerHTML;
            document.getElementById("log").append(progress);
        }
        $('#' + progress_id).find(".progress-bar").width((message.progress.value / message.progress.max * 100) + "%");
        if (message.progress.value === message.progress.max)
            $('#' + progress_id).attr("id", "");
    }
}

function debounce(func, delay) {
    let timeoutId;
    return function(...args) {
        clearTimeout(timeoutId);
        timeoutId = setTimeout(() => {
            func.apply(this, args);
        }, delay);
    };
}

String.prototype.hashCode = function () {
    var hash = 0,
        i, chr;
    if (this.length === 0) return hash;
    for (i = 0; i < this.length; i++) {
        chr = this.charCodeAt(i);
        hash = ((hash << 5) - hash) + chr;
        hash |= 0; // Convert to 32bit integer
    }
    return hash;
}