/*
 * Deterministic regression harness for the binary payload notification bug.
 *
 * Build from a Linux environment with Python development headers and
 * libsctp-dev, for example:
 *
 *   cc $(python3-config --cflags) -I. test_notification.c \
 *      $(python3-config --embed --ldflags) -o test_notification
 *   ./test_notification
 *
 * This invokes interpret_notification() directly with synthetic notification
 * buffers. It is a unit/regression test, not an SCTP socket E2E test.
 * An x86_64 run is not i386 evidence; repeat the same build and run in an
 * actual i386 userspace/container when 32-bit evidence is required.
 */

#define PY_SSIZE_T_CLEAN

#include <Python.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "_sctp.c"

static int fail(const char* message)
{
	fprintf(stderr, "FAIL: %s\n", message);
	if (PyErr_Occurred()) {
		PyErr_Print();
	}
	return 0;
}

static int expect_bytes(PyObject* dict, const unsigned char* expected,
							Py_ssize_t expected_size)
{
	PyObject* data = PyDict_GetItemString(dict, "data");
	const char* actual;
	Py_ssize_t actual_size;

	if (!data || !PyBytes_Check(data)) {
		return fail("notification data is not bytes");
	}
	if (PyBytes_AsStringAndSize(data, (char**)&actual, &actual_size) < 0) {
		return fail("could not inspect notification bytes");
	}
	if (actual_size != expected_size ||
				memcmp(actual, expected, (size_t)expected_size) != 0) {
		return fail("notification bytes were changed");
	}
	return 1;
}

static int expect_factory_bytes(PyObject* factory, PyObject* raw,
								const unsigned char* expected,
								Py_ssize_t expected_size)
{
	PyObject* notification = PyObject_CallFunctionObjArgs(factory, raw, NULL);
	PyObject* data;
	int result;

	if (!notification) {
		return fail("notification_factory failed for a valid notification");
	}
	data = PyObject_GetAttrString(notification, "data");
	if (!data) {
		Py_DECREF(notification);
		return fail("notification object has no data attribute");
	}
	result = PyBytes_Check(data) && PyBytes_Size(data) == expected_size &&
			memcmp(PyBytes_AsString(data), expected, (size_t)expected_size) == 0;
	Py_DECREF(data);
	Py_DECREF(notification);
	if (!result) {
		return fail("notification_factory did not preserve bytes payload");
	}
	return 1;
}

static int make_and_check_notification(PyObject* factory, unsigned short type,
								const unsigned char* payload,
								Py_ssize_t payload_size)
{
	size_t base_size = type == SCTP_SEND_FAILED ?
		sizeof(struct sctp_send_failed) : sizeof(struct sctp_remote_error);
	size_t total_size = base_size + (size_t)payload_size;
	unsigned char* raw = calloc(1, sizeof(union sctp_notification) +
							(size_t)payload_size);
	union sctp_notification* notification;
	PyObject* dict;
	int result;

	if (!raw) {
		return fail("could not allocate synthetic notification");
	}
	notification = (union sctp_notification*)raw;
	notification->sn_header.sn_type = type;
	notification->sn_header.sn_length = (uint32_t)total_size;
	if (type == SCTP_SEND_FAILED) {
		notification->sn_send_failed.ssf_error = 0x80000000U;
		notification->sn_send_failed.ssf_assoc_id = 0x7fffffffU;
	} else {
		notification->sn_remote_error.sre_error = 0x1234;
		notification->sn_remote_error.sre_assoc_id = 0x7fffffffU;
	}
	memcpy(raw + base_size, payload, (size_t)payload_size);

	dict = PyDict_New();
	if (!dict) {
		free(raw);
		return fail("could not allocate notification dictionary");
	}
	result = interpret_notification(dict, raw, (int)total_size) &&
		expect_bytes(dict, payload, payload_size);
	if (result && type == SCTP_SEND_FAILED) {
		result = PyDict_GetItemString(dict, "_info") != NULL;
	}
	if (result) {
		result = expect_factory_bytes(factory, dict, payload, payload_size);
	}
	Py_DECREF(dict);
	free(raw);
	return result;
}

static int expect_invalid_length(unsigned short type, int actual_size,
								uint32_t declared_length)
{
	unsigned char* raw = calloc(1, sizeof(union sctp_notification));
	union sctp_notification* notification;
	PyObject* dict;
	int result;

	if (!raw) {
		return fail("could not allocate malformed notification");
	}
	notification = (union sctp_notification*)raw;
	notification->sn_header.sn_type = type;
	notification->sn_header.sn_length = declared_length;
	dict = PyDict_New();
	if (!dict) {
		free(raw);
		return fail("could not allocate malformed notification dictionary");
	}
	result = !interpret_notification(dict, raw, actual_size) &&
			PyErr_ExceptionMatches(PyExc_ValueError);
	PyErr_Clear();
	Py_DECREF(dict);
	free(raw);
	if (!result) {
		return fail("malformed notification was not rejected safely");
	}
	return 1;
}

int main(void)
{
	static const unsigned char binary_payload[] = {0x00, 0x80, 0xff, 0xc3, 0x28};
	static const unsigned char empty_payload[] = {0};
	PyObject* sctp_module;
	PyObject* factory;
	PyObject* current_directory;
	int result = 1;

	if (PyImport_AppendInittab("_sctp", &PyInit__sctp) == -1) {
		fprintf(stderr, "FAIL: could not register _sctp module\n");
		return 1;
	}
	Py_Initialize();
	current_directory = PyUnicode_FromString(".");
	if (!current_directory ||
			PyList_Insert(PySys_GetObject("path"), 0, current_directory) < 0) {
		Py_XDECREF(current_directory);
		return fail("could not add the source directory to sys.path");
	}
	Py_DECREF(current_directory);
	sctp_module = PyImport_ImportModule("sctp");
	if (!sctp_module) {
		return fail("could not import sctp.py");
	}
	factory = PyObject_GetAttrString(sctp_module, "notification_factory");
	if (!factory) {
		Py_DECREF(sctp_module);
		return fail("could not get notification_factory");
	}

	result = make_and_check_notification(factory, SCTP_SEND_FAILED,
							binary_payload, (Py_ssize_t)sizeof(binary_payload));
	result = result && make_and_check_notification(factory, SCTP_REMOTE_ERROR,
							binary_payload, (Py_ssize_t)sizeof(binary_payload));
	result = result && make_and_check_notification(factory, SCTP_SEND_FAILED,
						empty_payload, 0);
	result = result && make_and_check_notification(factory, SCTP_REMOTE_ERROR,
						empty_payload, 0);
	result = result && expect_invalid_length(SCTP_SEND_FAILED, -1, 0);
	result = result && expect_invalid_length(SCTP_SEND_FAILED,
							(int)sizeof(struct sctp_send_failed) - 1,
							(uint32_t)sizeof(struct sctp_send_failed) - 1);
	result = result && expect_invalid_length(SCTP_REMOTE_ERROR,
							(int)sizeof(struct sctp_remote_error),
							(uint32_t)sizeof(struct sctp_remote_error) - 1);
	result = result && expect_invalid_length(SCTP_REMOTE_ERROR,
							(int)sizeof(struct sctp_remote_error),
							(uint32_t)sizeof(struct sctp_remote_error) + 1);

	Py_DECREF(factory);
	Py_DECREF(sctp_module);
	Py_Finalize();
	if (result) {
		printf("notification regression tests passed\n");
	}
	return result ? 0 : 1;
}
